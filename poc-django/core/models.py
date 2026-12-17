"""Data model for the proof of concept. Mirrors SPEC.md §3, trimmed to what the screens use."""
from django.db import models
from django.utils import timezone


class Technician(models.Model):
    name = models.CharField(max_length=120)
    email = models.EmailField()

    def __str__(self):
        return self.name

    @property
    def initials(self):
        return "".join(p[0] for p in self.name.split()[:2]).upper()


class Collaborator(models.Model):
    """A person the IT team supports. Never logs in."""

    name = models.CharField(max_length=120)
    department = models.CharField(max_length=120)
    role = models.CharField(max_length=120, blank=True)
    extension = models.CharField(max_length=20, blank=True)
    email = models.EmailField(blank=True)

    def __str__(self):
        return self.name


class Equipment(models.Model):
    KINDS = [
        ("desktop", "Desktop"),
        ("laptop", "Laptop"),
        ("printer", "Printer"),
        ("scanner", "Scanner"),
        ("monitor", "Monitor"),
        ("network", "Network"),
        ("phone", "Phone"),
        ("other", "Other"),
    ]
    # Operating system only applies to these kinds (SPEC §3).
    COMPUTER_KINDS = {"desktop", "laptop"}

    asset_code = models.CharField("N.º Património / Inventário", max_length=40, blank=True)
    kind = models.CharField(max_length=20, choices=KINDS)
    brand = models.CharField(max_length=80)
    model = models.CharField(max_length=120)
    serial = models.CharField(max_length=80, blank=True)
    operating_system = models.CharField(max_length=80, blank=True)
    location = models.CharField(max_length=120, blank=True)

    def __str__(self):
        return f"{self.brand} {self.model}"

    @property
    def has_os(self):
        return self.kind in self.COMPUTER_KINDS

    def save(self, *args, **kwargs):
        if not self.has_os:
            self.operating_system = ""
        super().save(*args, **kwargs)


class Ticket(models.Model):
    PRIORITIES = [("low", "Low"), ("normal", "Normal"), ("high", "High"), ("critical", "Critical")]
    CATEGORIES = [
        ("fault", "Fault"),
        ("software", "Software"),
        ("network", "Network / Internet"),
        ("printing", "Printing"),
        ("email", "E-mail"),
        ("system", "System / Application"),
        ("install", "Installation / Configuration"),
        ("maintenance", "Maintenance"),
        ("security", "Security"),
        ("access", "Access"),
        ("other", "Other"),
    ]
    STATUSES = [
        ("", "No result yet"),
        ("pending", "Pending"),
        ("sent_repair", "Sent to repair"),
        ("awaiting_part", "Awaiting part / material"),
        ("partial", "Partially solved"),
        ("solved", "Solved"),
        ("unsolved", "Unsolved"),
        ("replacement", "Replacement necessary"),
    ]
    FINAL_STATUSES = {"solved", "unsolved", "replacement"}

    number = models.PositiveIntegerField(unique=True)  # = N.º Ficha
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    category = models.CharField(max_length=20, choices=CATEGORIES, default="other")
    priority = models.CharField(max_length=10, choices=PRIORITIES, default="normal")
    requester = models.ForeignKey(Collaborator, on_delete=models.PROTECT, related_name="tickets")
    equipment = models.ForeignKey(Equipment, null=True, blank=True, on_delete=models.SET_NULL, related_name="tickets")
    assignee = models.ForeignKey(Technician, null=True, blank=True, on_delete=models.SET_NULL, related_name="tickets")
    status = models.CharField(max_length=20, choices=STATUSES, blank=True, default="")
    observations = models.TextField(blank=True)
    starred = models.BooleanField(default=False)
    opened_at = models.DateTimeField(default=timezone.now)
    closed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-number"]

    def __str__(self):
        return self.code

    @property
    def code(self):
        return f"T-{self.number:04d}"

    @property
    def is_closed(self):
        return self.status in self.FINAL_STATUSES


class WorkLogEntry(models.Model):
    """One step the technician did on a ticket (SPEC §4a)."""

    ticket = models.ForeignKey(Ticket, on_delete=models.CASCADE, related_name="log")
    author = models.ForeignKey(Technician, on_delete=models.PROTECT)
    created_at = models.DateTimeField(default=timezone.now)
    text = models.TextField()
    minutes = models.PositiveIntegerField(null=True, blank=True)
    is_status_change = models.BooleanField(default=False)

    class Meta:
        ordering = ["-created_at"]
