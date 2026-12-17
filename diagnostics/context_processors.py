# diagnostics/context_processors.py
from .models import SiteSettings, LabCentre


def site_settings(request):
    return {
        'site_settings': SiteSettings.load(),
        'lab_centres': LabCentre.objects.filter(is_active=True).order_by('id'),
    }