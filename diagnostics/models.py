# diagnostics/models.py
import re
import uuid
from urllib.parse import quote
from django.db import models
from django.contrib.auth.models import User
from django.core.validators import FileExtensionValidator


class LabTest(models.Model):
    CATEGORY_CHOICES = [
        ('GENERAL', 'General Health'),
        ('HEART', 'Heart & Lipid'),
        ('DIABETES', 'Diabetes'),
        ('THYROID', 'Thyroid'),
        ('LIVER', 'Liver'),
        ('KIDNEY', 'Kidney'),
        ('FEVER', 'Fever & Infection'),
        ('VITAMINS', 'Vitamins & Minerals'),
    ]

    name = models.CharField(max_length=200)
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, default='GENERAL')
    price = models.DecimalField(max_digits=8, decimal_places=2)
    image = models.ImageField(upload_to='test_images/', blank=True, null=True)
    fasting_required = models.BooleanField(default=False)
    home_collection_available = models.BooleanField(default=True)
    preparation_notes = models.TextField(blank=True, help_text="e.g., 10-12 hours fasting required")
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.name} (₹{self.price})"


class HealthPackage(models.Model):
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True, help_text="Short summary of who this package is for")
    tests = models.ManyToManyField(LabTest, related_name='packages')
    original_price = models.DecimalField(max_digits=8, decimal_places=2)
    discounted_price = models.DecimalField(max_digits=8, decimal_places=2)
    is_popular = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)

    @property
    def discount_percent(self):
        if self.original_price > 0 and self.discounted_price < self.original_price:
            return int(((self.original_price - self.discounted_price) / self.original_price) * 100)
        return 0

    def __str__(self):
        return f"{self.name} (₹{self.discounted_price})"


class HeroBanner(models.Model):
    title = models.CharField(max_length=150, blank=True, help_text="Optional heading shown on banner")
    subtitle = models.CharField(max_length=250, blank=True, help_text="Optional short offer text")
    image = models.ImageField(upload_to='banners/')
    button_text = models.CharField(max_length=50, default="Book Now", blank=True)
    button_link = models.CharField(max_length=200, default="/book/", blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.title or f"Banner #{self.id}"


class Booking(models.Model):
    COLLECTION_CHOICES = [
        ('HOME', 'Home Sample Collection'),
        ('LAB', 'Lab Visit Appointment'),
    ]
    STATUS_CHOICES = [
        ('PENDING', 'Booking Confirmed'),
        ('COLLECTED', 'Sample Collected'),
        ('PROCESSING', 'In Lab Processing'),
        ('REPORT_READY', 'Report Ready'),
    ]

    booking_id = models.CharField(max_length=12, unique=True, editable=False)
    patient = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    patient_name = models.CharField(max_length=150)
    phone = models.CharField(max_length=15)

    collection_type = models.CharField(max_length=10, choices=COLLECTION_CHOICES, default='HOME')
    time_slot = models.CharField(max_length=50, default='08:00 AM - 10:00 AM')
    address = models.TextField(blank=True, help_text="Required only for Home Sample Collection")

    tests = models.ManyToManyField(LabTest, blank=True)
    packages = models.ManyToManyField(HealthPackage, blank=True)
    prescription = models.FileField(
        upload_to='prescriptions/%Y/%m/',
        blank=True,
        null=True,
        validators=[FileExtensionValidator(['pdf', 'jpg', 'jpeg', 'png'])],
    )

    preferred_date = models.DateField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PENDING')
    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        if not self.booking_id:
            self.booking_id = f"LAB-{uuid.uuid4().hex[:6].upper()}"
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.booking_id} - {self.patient_name} ({self.status})"


class LabReport(models.Model):
    booking = models.ForeignKey(Booking, on_delete=models.CASCADE, related_name='reports')
    report_title = models.CharField(max_length=200, help_text="e.g., CBC Report, Thyroid Profile")
    report_pdf = models.FileField(
        upload_to='reports/%Y/%m/',
        validators=[FileExtensionValidator(['pdf'])],
    )
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if self.booking.status != 'REPORT_READY':
            self.booking.status = 'REPORT_READY'
            self.booking.save(update_fields=['status'])

    def __str__(self):
        return f"{self.report_title} ({self.booking.booking_id})"


class StaffAccess(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='staff_access')
    can_manage_bookings = models.BooleanField(default=True)
    can_upload_reports = models.BooleanField(default=True)
    can_manage_catalog = models.BooleanField(default=False)

    def __str__(self):
        return f"Access: {self.user.username}"


class SiteSettings(models.Model):
    lab_name = models.CharField(max_length=120, default="Demo Diagnostics")
    phone = models.CharField(max_length=25, default="+91 98765 43210")
    whatsapp_number = models.CharField(
        max_length=20,
        default="919876543210",
        blank=True,
        help_text="Country code ke saath, jaise 919876543210",
    )
    whatsapp_message = models.CharField(
        max_length=250,
        default="Hi, I would like to book a lab test or home sample collection.",
        blank=True,
    )
    email = models.EmailField(default="info@demodiagnostics.com", blank=True)
    opening_hours = models.CharField(max_length=120, default="Open Daily · 6:30 AM – 8:30 PM")
    primary_address = models.TextField(
        default="SCO 42, Sector 15 Main Market, Faridabad, Haryana",
        blank=True,
    )
    serviceable_pincodes = models.TextField(
        default="121001, 121002, 121003, 121004, 121005, 121006, 121007, 121008, 121009, 121010, 110044",
        blank=True,
        help_text="Comma-separated 6-digit pin codes",
    )

    @property
    def clean_whatsapp(self):
        return re.sub(r'\D', '', self.whatsapp_number or '')

    @property
    def clean_phone_href(self):
        return re.sub(r'[^\d+]', '', self.phone or '')

    @property
    def whatsapp_url(self):
        if not self.clean_whatsapp:
            return ''
        return f"https://wa.me/{self.clean_whatsapp}?text={quote(self.whatsapp_message or '')}"

    @property
    def pincode_list(self):
        return [p.strip() for p in re.split(r'[,\s]+', self.serviceable_pincodes or '') if p.strip()]

    @classmethod
    def load(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj

    def __str__(self):
        return f"Settings: {self.lab_name}"


class LabCentre(models.Model):
    name = models.CharField(max_length=150)
    badge_text = models.CharField(max_length=40, default="Open Daily", blank=True)
    address = models.TextField()
    timings = models.CharField(max_length=120, default="Mon – Sun: 6:30 AM – 8:30 PM")
    phone = models.CharField(max_length=25, blank=True, help_text="Blank chhodne par main phone use hoga")
    map_link = models.URLField(blank=True, help_text="Optional Google Maps link")
    is_active = models.BooleanField(default=True)

    @property
    def clean_phone_href(self):
        return re.sub(r'[^\d+]', '', self.phone or '')

    def __str__(self):
        return self.name