from accounting.core.config import INSTALLED_APPS as ACCOUNTING_APPS
from rail.catalogs.config import INSTALLED_APPS as RAIL_CATALOGS_APPS

INSTALLED_APPS = [*ACCOUNTING_APPS, *RAIL_CATALOGS_APPS, "nexus.certificates"]
