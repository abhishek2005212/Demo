# diagnostics/urls.py
from django.urls import path
from . import views

urlpatterns = [
    # --- Client Website ---
    path('', views.home, name='home'),
    path('book/', views.book_test, name='book_test'),
    path('track/', views.track_report, name='track_report'),

    # --- Staff Authentication ---
    path('staff/login/', views.staff_login, name='staff_login'),
    path('staff/logout/', views.staff_logout, name='staff_logout'),

    # --- Staff Dashboard & Bookings ---
    path('staff/dashboard/', views.staff_dashboard, name='staff_dashboard'),
    path('staff/upload/<int:booking_id>/', views.upload_report, name='upload_report'),
    path('staff/status/<int:booking_id>/', views.update_status, name='update_status'),
    path('staff/report/delete/<int:report_id>/', views.delete_report, name='delete_report'),
    path('staff/walkin/', views.staff_walkin_booking, name='staff_walkin_booking'),

    # --- Diagnostic Tests Management ---
    path('staff/add-test/', views.staff_add_test, name='staff_add_test'),
    path('staff/test/edit/<int:test_id>/', views.staff_edit_test, name='staff_edit_test'),
    path('staff/test/toggle/<int:test_id>/', views.staff_toggle_test, name='staff_toggle_test'),
    path('staff/test/delete/<int:test_id>/', views.staff_delete_test, name='staff_delete_test'),
    path('staff/test/category/<int:test_id>/', views.staff_update_test_category, name='staff_update_test_category'),

    # --- Health Packages Management ---
    path('staff/add-package/', views.staff_add_package, name='staff_add_package'),
    path('staff/package/edit/<int:package_id>/', views.staff_edit_package, name='staff_edit_package'),
    path('staff/package/delete/<int:package_id>/', views.staff_delete_package, name='staff_delete_package'),

    # --- Hero Banners Management ---
    path('staff/banner/add/', views.staff_add_banner, name='staff_add_banner'),
    path('staff/banner/toggle/<int:banner_id>/', views.staff_toggle_banner, name='staff_toggle_banner'),
    path('staff/banner/delete/<int:banner_id>/', views.staff_delete_banner, name='staff_delete_banner'),

    # --- Owner-Only Staff Management ---
    path('staff/member/add/', views.staff_add_member, name='staff_add_member'),
    path('staff/member/access/<int:user_id>/', views.staff_update_access, name='staff_update_access'),
    path('staff/member/password/<int:user_id>/', views.staff_reset_password, name='staff_reset_password'),
    path('staff/member/delete/<int:user_id>/', views.staff_delete_member, name='staff_delete_member'),

    # --- Lab Settings & Centres (Owner Only) ---
    path('staff/settings/update/', views.staff_update_settings, name='staff_update_settings'),
    path('staff/centre/add/', views.staff_add_centre, name='staff_add_centre'),
    path('staff/centre/edit/<int:centre_id>/', views.staff_edit_centre, name='staff_edit_centre'),
    path('staff/centre/delete/<int:centre_id>/', views.staff_delete_centre, name='staff_delete_centre'),
]