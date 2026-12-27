from django.contrib.admin.apps import AdminConfig


class BackOfficeAdminConfig(AdminConfig):
    """
    Remplace django.contrib.admin dans INSTALLED_APPS : même admin (découverte des modules
    admin.py), mais avec le site du back-office (site.py) à la place du site par défaut.
    """
    default_site = 'apps.back_office.site.SiteBackOffice'
