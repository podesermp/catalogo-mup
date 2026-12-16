from django.contrib.admin.apps import AdminConfig


class CatalogoAdminConfig(AdminConfig):
    default_site = "config.admin_site.CatalogoAdminSite"
