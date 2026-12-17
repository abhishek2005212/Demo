# diagnostics/views.py
from datetime import date
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.contrib import messages
from django.db.models import Sum, Q
from .models import (
    LabTest,
    HealthPackage,
    HeroBanner,
    Booking,
    LabReport,
    StaffAccess,
    SiteSettings,
    LabCentre,
)


# ================= HELPER =================

def get_user_access(user):
    if user.is_superuser:
        return {'bookings': True, 'reports': True, 'catalog': True}
    access, _ = StaffAccess.objects.get_or_create(user=user)
    return {
        'bookings': access.can_manage_bookings,
        'reports': access.can_upload_reports,
        'catalog': access.can_manage_catalog,
    }


# ================= CLIENT VIEWS =================

def home(request):
    tests = LabTest.objects.filter(is_active=True)
    packages = HealthPackage.objects.filter(is_active=True).prefetch_related('tests')
    banners = HeroBanner.objects.filter(is_active=True).order_by('-created_at')
    return render(request, 'diagnostics/home.html', {
        'tests': tests,
        'packages': packages,
        'banners': banners,
    })


def book_test(request):
    tests = LabTest.objects.filter(is_active=True)
    packages = HealthPackage.objects.filter(is_active=True)
    preselected_package = request.GET.get('package')
    preselected_test = request.GET.get('test')

    if request.method == 'POST':
        collection_type = request.POST.get('collection_type', 'HOME')
        address = request.POST.get('address', '').strip()
        if collection_type == 'LAB':
            address = "In-Lab Visit Appointment"

        booking = Booking.objects.create(
            patient=request.user if request.user.is_authenticated else None,
            patient_name=request.POST.get('patient_name'),
            phone=request.POST.get('phone'),
            collection_type=collection_type,
            time_slot=request.POST.get('time_slot', '08:00 AM - 10:00 AM'),
            address=address,
            preferred_date=request.POST.get('preferred_date'),
            prescription=request.FILES.get('prescription'),
        )
        selected_tests = request.POST.getlist('tests')
        selected_packages = request.POST.getlist('packages')
        if selected_tests:
            booking.tests.set(selected_tests)
            # Agar koi Lab-Only test select hua hai toh LAB visit enforce karo
            if LabTest.objects.filter(id__in=selected_tests, home_collection_available=False).exists():
                booking.collection_type = 'LAB'
                booking.address = "In-Lab Visit Appointment"
                booking.save(update_fields=['collection_type', 'address'])
        if selected_packages:
            booking.packages.set(selected_packages)

        messages.success(request, f"Appointment confirmed! Your Booking ID is {booking.booking_id}")
        return redirect('track_report')

    return render(request, 'diagnostics/book.html', {
        'tests': tests,
        'packages': packages,
        'preselected_package': preselected_package,
        'preselected_test': preselected_test,
        'today': date.today().isoformat(),
    })


def track_report(request):
    booking = None
    if request.method == 'POST':
        b_id = request.POST.get('booking_id', '').strip().upper()
        phone = request.POST.get('phone', '').strip()
        booking = Booking.objects.filter(booking_id=b_id, phone=phone).first()
        if not booking:
            messages.error(request, "No booking found. Please check your Booking ID and Phone Number.")

    return render(request, 'diagnostics/track.html', {'booking': booking})


# ================= STAFF AUTH VIEWS =================

def staff_login(request):
    if request.user.is_authenticated and request.user.is_staff:
        return redirect('staff_dashboard')

    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(request, username=username, password=password)

        if user is not None and user.is_staff:
            login(request, user)
            return redirect('staff_dashboard')
        messages.error(request, "Invalid credentials or insufficient staff permissions.")

    return render(request, 'diagnostics/staff_login.html')


def staff_logout(request):
    logout(request)
    messages.success(request, "You have been logged out successfully.")
    return redirect('staff_login')


# ================= STAFF DASHBOARD =================

@staff_member_required(login_url='staff_login')
def staff_dashboard(request):
    perms = get_user_access(request.user)
    default_tab = 'bookings' if (perms['bookings'] or perms['reports']) else ('tests' if perms['catalog'] else 'bookings')

    query = request.GET.get('q', '').strip()
    status_filter = request.GET.get('status', '')
    type_filter = request.GET.get('type', '')
    active_tab = request.GET.get('tab', default_tab)

    bookings = Booking.objects.prefetch_related('tests', 'packages', 'reports').order_by('-created_at')
    all_tests = LabTest.objects.all().order_by('category', 'name')
    all_packages = HealthPackage.objects.prefetch_related('tests').order_by('-id')
    all_banners = HeroBanner.objects.all().order_by('-created_at')
    all_centres = LabCentre.objects.all().order_by('id')

    total_bookings = bookings.count()
    pending_count = bookings.filter(status__in=['PENDING', 'COLLECTED', 'PROCESSING']).count()
    ready_count = bookings.filter(status='REPORT_READY').count()

    tests_revenue = Booking.objects.aggregate(total=Sum('tests__price'))['total'] or 0
    packages_revenue = Booking.objects.aggregate(total=Sum('packages__discounted_price'))['total'] or 0
    total_revenue = tests_revenue + packages_revenue

    if status_filter:
        bookings = bookings.filter(status=status_filter)
    if type_filter:
        bookings = bookings.filter(collection_type=type_filter)
    if query:
        bookings = bookings.filter(
            Q(booking_id__icontains=query) |
            Q(phone__icontains=query) |
            Q(patient_name__icontains=query)
        )

    staff_members = []
    if request.user.is_superuser:
        staff_users = User.objects.filter(is_staff=True, is_superuser=False).order_by('username')
        for u in staff_users:
            acc, _ = StaffAccess.objects.get_or_create(user=u)
            staff_members.append({'user': u, 'access': acc})

    context = {
        'active_tab': active_tab,
        'bookings': bookings,
        'all_tests': all_tests,
        'all_packages': all_packages,
        'all_banners': all_banners,
        'all_centres': all_centres,
        'site_settings': SiteSettings.load(),
        'category_choices': LabTest.CATEGORY_CHOICES,
        'staff_members': staff_members,
        'perms': perms,
        'query': query,
        'status_filter': status_filter,
        'type_filter': type_filter,
        'total_bookings': total_bookings,
        'pending_count': pending_count,
        'ready_count': ready_count,
        'total_revenue': total_revenue,
        'today': date.today().isoformat(),
    }
    return render(request, 'diagnostics/staff_dashboard.html', context)


# ================= BOOKINGS & REPORTS ACTIONS =================

@staff_member_required(login_url='staff_login')
def upload_report(request, booking_id):
    if not get_user_access(request.user)['reports']:
        messages.error(request, "You do not have permission to upload reports.")
        return redirect('staff_dashboard')

    if request.method == 'POST':
        booking = get_object_or_404(Booking, id=booking_id)
        report_title = request.POST.get('report_title')
        report_pdf = request.FILES.get('report_pdf')

        if report_pdf:
            LabReport.objects.create(
                booking=booking,
                report_title=report_title or "Lab Report",
                report_pdf=report_pdf,
            )
            messages.success(request, f"PDF report uploaded for {booking.booking_id}.")
    return redirect('/staff/dashboard/?tab=bookings')


@staff_member_required(login_url='staff_login')
def update_status(request, booking_id):
    if not get_user_access(request.user)['bookings']:
        messages.error(request, "You do not have permission to update booking status.")
        return redirect('staff_dashboard')

    if request.method == 'POST':
        booking = get_object_or_404(Booking, id=booking_id)
        new_status = request.POST.get('status')
        if new_status in dict(Booking.STATUS_CHOICES):
            booking.status = new_status
            booking.save()
            messages.success(request, f"Status updated for {booking.booking_id}.")
    return redirect('/staff/dashboard/?tab=bookings')


@staff_member_required(login_url='staff_login')
def delete_report(request, report_id):
    if not get_user_access(request.user)['reports']:
        messages.error(request, "You do not have permission to delete reports.")
        return redirect('staff_dashboard')

    if request.method == 'POST':
        report = get_object_or_404(LabReport, id=report_id)
        report.delete()
        messages.success(request, "PDF report removed successfully.")
    return redirect('/staff/dashboard/?tab=bookings')


@staff_member_required(login_url='staff_login')
def staff_walkin_booking(request):
    if not get_user_access(request.user)['bookings']:
        messages.error(request, "You do not have permission to register walk-in bookings.")
        return redirect('staff_dashboard')

    if request.method == 'POST':
        booking = Booking.objects.create(
            patient_name=request.POST.get('patient_name'),
            phone=request.POST.get('phone'),
            collection_type='LAB',
            address="Walk-in Patient (Lab Visit)",
            preferred_date=request.POST.get('preferred_date') or date.today(),
            status='COLLECTED',
        )
        selected_tests = request.POST.getlist('tests')
        selected_packages = request.POST.getlist('packages')
        if selected_tests:
            booking.tests.set(selected_tests)
        if selected_packages:
            booking.packages.set(selected_packages)
        messages.success(request, f"Walk-in booking created! ID: {booking.booking_id}")
    return redirect('/staff/dashboard/?tab=bookings')


# ================= DIAGNOSTIC TESTS ACTIONS =================

@staff_member_required(login_url='staff_login')
def staff_add_test(request):
    if not get_user_access(request.user)['catalog']:
        messages.error(request, "You do not have permission to manage tests.")
        return redirect('staff_dashboard')

    if request.method == 'POST':
        name = request.POST.get('name', '').strip()
        if name:
            LabTest.objects.create(
                name=name,
                category=request.POST.get('category', 'GENERAL'),
                price=request.POST.get('price'),
                image=request.FILES.get('image'),
                fasting_required=request.POST.get('fasting_required') == 'on',
                home_collection_available=request.POST.get('home_collection_available') == 'on',
                preparation_notes=request.POST.get('preparation_notes', ''),
            )
            messages.success(request, f"New test '{name}' added to catalog.")
    return redirect('/staff/dashboard/?tab=tests')


@staff_member_required(login_url='staff_login')
def staff_edit_test(request, test_id):
    if not get_user_access(request.user)['catalog']:
        messages.error(request, "You do not have permission to edit tests.")
        return redirect('staff_dashboard')

    if request.method == 'POST':
        test = get_object_or_404(LabTest, id=test_id)
        test.name = request.POST.get('name', test.name).strip()
        test.category = request.POST.get('category', test.category)
        test.price = request.POST.get('price', test.price)
        test.fasting_required = request.POST.get('fasting_required') == 'on'
        test.home_collection_available = request.POST.get('home_collection_available') == 'on'
        test.preparation_notes = request.POST.get('preparation_notes', '')
        if request.FILES.get('image'):
            test.image = request.FILES.get('image')
        test.save()
        messages.success(request, f"Test '{test.name}' updated successfully.")
    return redirect('/staff/dashboard/?tab=tests')


@staff_member_required(login_url='staff_login')
def staff_toggle_test(request, test_id):
    if not get_user_access(request.user)['catalog']:
        messages.error(request, "You do not have permission to manage tests.")
        return redirect('staff_dashboard')

    if request.method == 'POST':
        test = get_object_or_404(LabTest, id=test_id)
        test.is_active = not test.is_active
        test.save(update_fields=['is_active'])
        state = "activated" if test.is_active else "hidden from website"
        messages.success(request, f"Test '{test.name}' {state}.")
    return redirect('/staff/dashboard/?tab=tests')


@staff_member_required(login_url='staff_login')
def staff_delete_test(request, test_id):
    if not get_user_access(request.user)['catalog']:
        messages.error(request, "You do not have permission to delete tests.")
        return redirect('staff_dashboard')

    if request.method == 'POST':
        test = get_object_or_404(LabTest, id=test_id)
        test.delete()
        messages.success(request, "Lab test deleted successfully.")
    return redirect('/staff/dashboard/?tab=tests')


@staff_member_required(login_url='staff_login')
def staff_update_test_category(request, test_id):
    if not get_user_access(request.user)['catalog']:
        messages.error(request, "You do not have permission to update test categories.")
        return redirect('staff_dashboard')

    if request.method == 'POST':
        test = get_object_or_404(LabTest, id=test_id)
        new_cat = request.POST.get('category')
        if new_cat in dict(LabTest.CATEGORY_CHOICES):
            test.category = new_cat
            test.save(update_fields=['category'])
            messages.success(request, f"Category updated for '{test.name}'.")
    return redirect('/staff/dashboard/?tab=tests')


# ================= HEALTH PACKAGES ACTIONS =================

@staff_member_required(login_url='staff_login')
def staff_add_package(request):
    if not get_user_access(request.user)['catalog']:
        messages.error(request, "You do not have permission to manage packages.")
        return redirect('staff_dashboard')

    if request.method == 'POST':
        pkg = HealthPackage.objects.create(
            name=request.POST.get('name', '').strip(),
            description=request.POST.get('description', ''),
            original_price=request.POST.get('original_price'),
            discounted_price=request.POST.get('discounted_price'),
            is_popular=request.POST.get('is_popular') == 'on',
        )
        selected_tests = request.POST.getlist('tests')
        if selected_tests:
            pkg.tests.set(selected_tests)
        messages.success(request, f"Health package '{pkg.name}' created successfully.")
    return redirect('/staff/dashboard/?tab=packages')


@staff_member_required(login_url='staff_login')
def staff_edit_package(request, package_id):
    if not get_user_access(request.user)['catalog']:
        messages.error(request, "You do not have permission to edit packages.")
        return redirect('staff_dashboard')

    if request.method == 'POST':
        pkg = get_object_or_404(HealthPackage, id=package_id)
        pkg.name = request.POST.get('name', pkg.name).strip()
        pkg.description = request.POST.get('description', '')
        pkg.original_price = request.POST.get('original_price', pkg.original_price)
        pkg.discounted_price = request.POST.get('discounted_price', pkg.discounted_price)
        pkg.is_popular = request.POST.get('is_popular') == 'on'
        pkg.save()
        selected_tests = request.POST.getlist('tests')
        pkg.tests.set(selected_tests)
        messages.success(request, f"Package '{pkg.name}' updated successfully.")
    return redirect('/staff/dashboard/?tab=packages')


@staff_member_required(login_url='staff_login')
def staff_delete_package(request, package_id):
    if not get_user_access(request.user)['catalog']:
        messages.error(request, "You do not have permission to delete packages.")
        return redirect('staff_dashboard')

    if request.method == 'POST':
        pkg = get_object_or_404(HealthPackage, id=package_id)
        pkg.delete()
        messages.success(request, "Health package deleted successfully.")
    return redirect('/staff/dashboard/?tab=packages')


# ================= HERO BANNERS ACTIONS =================

@staff_member_required(login_url='staff_login')
def staff_add_banner(request):
    if not get_user_access(request.user)['catalog']:
        messages.error(request, "You do not have permission to manage banners.")
        return redirect('staff_dashboard')

    if request.method == 'POST' and request.FILES.get('image'):
        HeroBanner.objects.create(
            title=request.POST.get('title', '').strip(),
            subtitle=request.POST.get('subtitle', '').strip(),
            image=request.FILES.get('image'),
            button_text=request.POST.get('button_text', 'Book Now').strip(),
            button_link=request.POST.get('button_link', '/book/').strip() or '/book/',
            is_active=True,
        )
        messages.success(request, "New homepage banner uploaded successfully.")
    return redirect('/staff/dashboard/?tab=banners')


@staff_member_required(login_url='staff_login')
def staff_toggle_banner(request, banner_id):
    if not get_user_access(request.user)['catalog']:
        messages.error(request, "You do not have permission to manage banners.")
        return redirect('staff_dashboard')

    if request.method == 'POST':
        banner = get_object_or_404(HeroBanner, id=banner_id)
        banner.is_active = not banner.is_active
        banner.save(update_fields=['is_active'])
        messages.success(request, "Banner visibility updated.")
    return redirect('/staff/dashboard/?tab=banners')


@staff_member_required(login_url='staff_login')
def staff_delete_banner(request, banner_id):
    if not get_user_access(request.user)['catalog']:
        messages.error(request, "You do not have permission to delete banners.")
        return redirect('staff_dashboard')

    if request.method == 'POST':
        banner = get_object_or_404(HeroBanner, id=banner_id)
        banner.delete()
        messages.success(request, "Banner deleted successfully.")
    return redirect('/staff/dashboard/?tab=banners')


# ================= OWNER-ONLY STAFF MANAGEMENT =================

@staff_member_required(login_url='staff_login')
def staff_add_member(request):
    if not request.user.is_superuser:
        messages.error(request, "Only the Lab Owner can manage staff accounts.")
        return redirect('/staff/dashboard/?tab=bookings')

    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '').strip()
        if User.objects.filter(username=username).exists():
            messages.error(request, f"Username '{username}' already exists.")
        elif username and password:
            user = User.objects.create_user(username=username, password=password)
            user.is_staff = True
            user.save()
            StaffAccess.objects.create(
                user=user,
                can_manage_bookings=request.POST.get('can_manage_bookings') == 'on',
                can_upload_reports=request.POST.get('can_upload_reports') == 'on',
                can_manage_catalog=request.POST.get('can_manage_catalog') == 'on',
            )
            messages.success(request, f"Staff account '{username}' created successfully.")
    return redirect('/staff/dashboard/?tab=staff')


@staff_member_required(login_url='staff_login')
def staff_update_access(request, user_id):
    if not request.user.is_superuser:
        return redirect('/staff/dashboard/?tab=bookings')

    if request.method == 'POST':
        staff_user = get_object_or_404(User, id=user_id, is_superuser=False)
        acc, _ = StaffAccess.objects.get_or_create(user=staff_user)
        acc.can_manage_bookings = request.POST.get('can_manage_bookings') == 'on'
        acc.can_upload_reports = request.POST.get('can_upload_reports') == 'on'
        acc.can_manage_catalog = request.POST.get('can_manage_catalog') == 'on'
        acc.save()
        messages.success(request, f"Feature access updated for '{staff_user.username}'.")
    return redirect('/staff/dashboard/?tab=staff')


@staff_member_required(login_url='staff_login')
def staff_reset_password(request, user_id):
    if not request.user.is_superuser:
        return redirect('/staff/dashboard/?tab=bookings')

    if request.method == 'POST':
        staff_user = get_object_or_404(User, id=user_id, is_superuser=False)
        new_pass = request.POST.get('new_password', '').strip()
        if new_pass:
            staff_user.set_password(new_pass)
            staff_user.save()
            messages.success(request, f"Password updated for '{staff_user.username}'.")
    return redirect('/staff/dashboard/?tab=staff')


@staff_member_required(login_url='staff_login')
def staff_delete_member(request, user_id):
    if not request.user.is_superuser:
        return redirect('/staff/dashboard/?tab=bookings')

    if request.method == 'POST':
        staff_user = get_object_or_404(User, id=user_id, is_superuser=False)
        staff_user.delete()
        messages.success(request, "Staff account removed.")
    return redirect('/staff/dashboard/?tab=staff')


# ================= LAB SETTINGS & CENTRES (OWNER ONLY) =================

@staff_member_required(login_url='staff_login')
def staff_update_settings(request):
    if not request.user.is_superuser:
        messages.error(request, "Only the Lab Owner can edit site settings.")
        return redirect('/staff/dashboard/?tab=bookings')

    if request.method == 'POST':
        settings_obj = SiteSettings.load()
        lab_name = request.POST.get('lab_name', '').strip()
        if lab_name:
            settings_obj.lab_name = lab_name
        settings_obj.phone = request.POST.get('phone', settings_obj.phone).strip()
        settings_obj.whatsapp_number = request.POST.get('whatsapp_number', '').strip()
        settings_obj.whatsapp_message = request.POST.get('whatsapp_message', '').strip()
        settings_obj.email = request.POST.get('email', '').strip()
        settings_obj.opening_hours = request.POST.get('opening_hours', '').strip()
        settings_obj.primary_address = request.POST.get('primary_address', '').strip()
        settings_obj.serviceable_pincodes = request.POST.get('serviceable_pincodes', '').strip()
        settings_obj.save()
        messages.success(request, "Lab contact details, WhatsApp, and settings updated.")
    return redirect('/staff/dashboard/?tab=settings')


@staff_member_required(login_url='staff_login')
def staff_add_centre(request):
    if not request.user.is_superuser:
        return redirect('/staff/dashboard/?tab=bookings')

    if request.method == 'POST':
        name = request.POST.get('name', '').strip()
        address = request.POST.get('address', '').strip()
        if name and address:
            LabCentre.objects.create(
                name=name,
                badge_text=request.POST.get('badge_text', 'Open Daily').strip(),
                address=address,
                timings=request.POST.get('timings', '').strip(),
                phone=request.POST.get('phone', '').strip(),
                map_link=request.POST.get('map_link', '').strip(),
                is_active=request.POST.get('is_active') == 'on',
            )
            messages.success(request, f"New lab centre '{name}' added successfully.")
    return redirect('/staff/dashboard/?tab=settings')


@staff_member_required(login_url='staff_login')
def staff_edit_centre(request, centre_id):
    if not request.user.is_superuser:
        return redirect('/staff/dashboard/?tab=bookings')

    if request.method == 'POST':
        centre = get_object_or_404(LabCentre, id=centre_id)
        name = request.POST.get('name', '').strip()
        address = request.POST.get('address', '').strip()
        if name:
            centre.name = name
        if address:
            centre.address = address
        centre.badge_text = request.POST.get('badge_text', '').strip()
        centre.timings = request.POST.get('timings', '').strip()
        centre.phone = request.POST.get('phone', '').strip()
        centre.map_link = request.POST.get('map_link', '').strip()
        centre.is_active = request.POST.get('is_active') == 'on'
        centre.save()
        messages.success(request, f"Centre '{centre.name}' updated.")
    return redirect('/staff/dashboard/?tab=settings')


@staff_member_required(login_url='staff_login')
def staff_delete_centre(request, centre_id):
    if not request.user.is_superuser:
        return redirect('/staff/dashboard/?tab=bookings')

    if request.method == 'POST':
        centre = get_object_or_404(LabCentre, id=centre_id)
        centre.delete()
        messages.success(request, "Lab centre deleted.")
    return redirect('/staff/dashboard/?tab=settings')