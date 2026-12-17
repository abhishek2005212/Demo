from django.contrib import admin

# Register your models here.
# diagnostics/admin.py
from django.contrib import admin
from .models import LabTest, Booking, LabReport

class LabReportInline(admin.TabularInline):
    model = LabReport
    extra = 1  # Ek blank PDF upload row hamesha dikhegi

@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = ('booking_id', 'patient_name', 'phone', 'preferred_date', 'status')
    list_filter = ('status', 'preferred_date')
    search_fields = ('booking_id', 'patient_name', 'phone')
    inlines = [LabReportInline]  # Booking ke andar hi direct PDF upload

@admin.register(LabTest)
class LabTestAdmin(admin.ModelAdmin):
    list_display = ('name', 'price', 'fasting_required', 'is_active')
    search_fields = ('name',)

    # diagnostics/admin.py
from .models import LabTest, HealthPackage, Booking, LabReport

@admin.register(HealthPackage)
class HealthPackageAdmin(admin.ModelAdmin):
    list_display = ('name', 'original_price', 'discounted_price', 'is_popular', 'is_active')
    filter_horizontal = ('tests',)