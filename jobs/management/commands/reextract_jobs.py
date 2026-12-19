"""
Re-runs the enrichment pipeline over jobs already in the database, after
the extractors improve: seniority, years of experience, employment type,
work model, category, language, visa sponsorship and quality score.

    python manage.py reextract_jobs            # dry run: report what would change
    python manage.py reextract_jobs --apply    # write the changes

With --apply it also removes (after writing a CSV backup):
  * non-tech listings from general-purpose boards (same rule the scraper
    pipeline now applies to new listings), and
  * duplicate listings of the same job on several boards, keeping the most
    complete one.
"""
import csv
import os
import sys
from collections import Counter, defaultdict
from datetime import datetime

from django.core.management.base import BaseCommand
from django.db.models import Count
from django.db.models.functions import Lower

from jobs.models import Job

from django.conf import settings  # noqa: E402

_SCRAPER_ROOT = os.path.join(str(settings.BASE_DIR), 'scraper_service')
if _SCRAPER_ROOT not in sys.path:
    sys.path.insert(0, _SCRAPER_ROOT)
from scraper_service.utils import (  # noqa: E402
    classify_role, compute_quality_score, detect_employment_type, detect_language,
    detect_remote_type, detect_visa_sponsorship, extract_experience_years,
    extract_seniority, is_tech_job,
)
from scraper_service.pipelines import GENERAL_BOARDS, CAREERS_SOURCE  # noqa: E402

# Sources whose seniority / employment type came from structured API data
# (kept as a hint / kept as-is); everything else was guessed from text and
# is recomputed with the new rules.
STRUCTURED_SENIORITY = {'Jobicy'}
STRUCTURED_EMPLOYMENT = {'Jobicy', 'Remotive', 'RemoteOK'}

FIELDS = ['seniority', 'experience_years', 'employment_type', 'remote_type', 'category',
          'language', 'visa_sponsorship', 'quality_score']
BACKUP_FIELDS = ['id', 'title', 'company', 'location', 'url', 'source', 'posted_at', 'category',
                 'seniority', 'salary_min', 'salary_max', 'currency']


class Command(BaseCommand):
    help = "Re-run job enrichment with the current extractors (dry run unless --apply)."

    def add_arguments(self, parser):
        parser.add_argument('--apply', action='store_true', help="Write changes and delete rejects")
        parser.add_argument('--backup-dir', default='/app/backups')

    def handle(self, *args, **opts):
        apply = opts['apply']
        changed = Counter()
        transitions = defaultdict(Counter)
        to_update, non_tech_ids = [], []
        total = 0

        qs = Job.objects.only('id', 'title', 'description', 'location', 'source', 'skills',
                              'salary_min', 'salary_max', 'company_logo', 'posted_at', *FIELDS)
        for job in qs.iterator(chunk_size=1000):
            total += 1
            title, desc = job.title or '', job.description or ''
            years = extract_experience_years(desc)
            hint = job.seniority if job.source in STRUCTURED_SENIORITY else None
            new = {
                'experience_years': years,
                'seniority': extract_seniority(title, desc, years, hint=hint),
                'category': classify_role(title, job.skills or []),
                'language': detect_language(f"{title}. {desc}"),
                'visa_sponsorship': detect_visa_sponsorship(desc),
            }
            if job.source not in STRUCTURED_EMPLOYMENT or not job.employment_type:
                # Re-detect. Where the text says nothing, keep the stored
                # value (often from the source's own data, e.g. Arbeitnow's
                # job types) unless it is one the old rules got wrong a lot:
                # "employment contract" -> Contract, "our interns" -> Internship.
                detected = detect_employment_type(title, desc)
                keep = job.employment_type if job.employment_type not in ('Contract', 'Internship') else ''
                new['employment_type'] = detected or keep
            if job.remote_type in ('', 'Not Specified', 'Unknown', None):
                new['remote_type'] = detect_remote_type(title, job.location or '', desc)

            merged = {f: new.get(f, getattr(job, f)) for f in FIELDS}
            merged['quality_score'] = compute_quality_score(
                description=desc, skills=job.skills or [], salary_min=job.salary_min,
                salary_max=job.salary_max, seniority=merged['seniority'],
                remote_type=merged['remote_type'], employment_type=merged['employment_type'],
                company_logo=job.company_logo, posted_at=job.posted_at)

            dirty = False
            for field in FIELDS:
                if getattr(job, field) != merged[field]:
                    changed[field] += 1
                    if field in ('seniority', 'category', 'employment_type', 'remote_type'):
                        transitions[field][(getattr(job, field), merged[field])] += 1
                    setattr(job, field, merged[field])
                    dirty = True
            if dirty:
                to_update.append(job)

            if job.source in GENERAL_BOARDS and not is_tech_job(merged['category'], job.skills or [], title):
                non_tech_ids.append(job.id)

            if apply and len(to_update) >= 1000:
                Job.objects.bulk_update(to_update, FIELDS)
                to_update = []

        if apply and to_update:
            Job.objects.bulk_update(to_update, FIELDS)

        self.stdout.write(f"Jobs scanned: {total}")
        for field in FIELDS:
            self.stdout.write(f"  {field:<18} changed on {changed[field]}")
        for field, counter in transitions.items():
            self.stdout.write(f"  top {field} moves: " + "; ".join(
                f"{a or '—'} → {b or '—'} ×{n}" for (a, b), n in counter.most_common(8)))

        duplicate_ids = self._duplicates()
        self.stdout.write(f"Non-tech listings from general boards: {len(non_tech_ids)}")
        self.stdout.write(f"Duplicate listings (same title + company, a better copy kept): {len(duplicate_ids)}")

        if not apply:
            self.stdout.write(self.style.WARNING("Dry run: nothing written. Re-run with --apply."))
            return

        removal = sorted(set(non_tech_ids) | set(duplicate_ids))
        if removal:
            os.makedirs(opts['backup_dir'], exist_ok=True)
            path = os.path.join(opts['backup_dir'],
                                f"removed-jobs-{datetime.now():%Y%m%d-%H%M}.csv")
            with open(path, 'w', newline='', encoding='utf-8') as fh:
                writer = csv.writer(fh)
                writer.writerow(BACKUP_FIELDS + ['reason'])
                non_tech = set(non_tech_ids)
                for row in Job.objects.filter(id__in=removal).values_list(*BACKUP_FIELDS).iterator():
                    writer.writerow(list(row) + ['non-tech' if row[0] in non_tech else 'duplicate'])
            for start in range(0, len(removal), 2000):
                Job.objects.filter(id__in=removal[start:start + 2000]).delete()
            self.stdout.write(f"Removed {len(removal)} listings; backup at {path}")
        self.stdout.write(self.style.SUCCESS("Reprocessing applied."))

    @staticmethod
    def _duplicates():
        """
        Cross-board copies of the same job (same title + company on another
        source). The best copy is kept (an employer's careers page first,
        then the most complete); copies on that same source are kept too,
        since one company posts the same title for several cities.
        """
        groups = (Job.objects.exclude(company__in=['', 'Unknown', 'Unknown Company'])
                  .annotate(t=Lower('title'), c=Lower('company'))
                  .values('t', 'c').annotate(n=Count('id'), sources=Count('source', distinct=True))
                  .filter(n__gt=1, sources__gt=1))
        keys = {(g['t'], g['c']) for g in groups}
        if not keys:
            return []
        members = defaultdict(list)
        rows = (Job.objects.annotate(t=Lower('title'), c=Lower('company'))
                .filter(t__in={k[0] for k in keys}, c__in={k[1] for k in keys})
                .values_list('id', 't', 'c', 'source', 'quality_score', 'posted_at'))
        for job_id, t, c, source, quality, posted in rows:
            if (t, c) in keys:
                members[(t, c)].append((source == CAREERS_SOURCE, quality, posted or datetime.min.date(), job_id, source))
        losers = []
        for copies in members.values():
            copies.sort(reverse=True)
            best_source = copies[0][4]
            losers += [c[3] for c in copies if c[4] != best_source]
        return losers
