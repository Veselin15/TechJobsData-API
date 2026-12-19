from django.db import models
from django.contrib.auth import get_user_model
from jobs.models import Job

User = get_user_model()

class JobAlert(models.Model):
    """
    An email subscription to new jobs matching a search. Created confirmed
    only after the subscriber clicks the link in the confirmation email.
    """
    FREQUENCY_CHOICES = [('daily', 'Daily'), ('weekly', 'Weekly')]

    email = models.EmailField()
    keyword = models.CharField(max_length=100)
    location = models.CharField(max_length=100, blank=True)
    remote_only = models.BooleanField(default=False)
    frequency = models.CharField(max_length=10, choices=FREQUENCY_CHOICES, default='daily')
    token = models.CharField(max_length=64, unique=True, null=True, blank=True)
    confirmed = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    last_sent = models.DateTimeField(auto_now_add=True)  # new jobs are those created after this
    is_active = models.BooleanField(default=True)

    def save(self, *args, **kwargs):
        if not self.token:
            import secrets
            self.token = secrets.token_urlsafe(32)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.email} -> {self.keyword}"

class SavedJob(models.Model):
    """
    A 'Bookmark' connecting a User to a Job.
    """
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='saved_jobs')
    job = models.ForeignKey(Job, on_delete=models.CASCADE, related_name='saved_by')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('user', 'job')  # Prevent saving the same job twice

    def __str__(self):
        return f"{self.user.email} saved {self.job.title}"