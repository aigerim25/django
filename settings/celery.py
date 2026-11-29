from celery import Celery 

from settings.environment import set_settings_module

CELERY_APP_NAME = 'settings'
CELERY_SETTINGS_NAMESPACE = 'CELERY'

set_settings_module()

app = Celery(CELERY_APP_NAME)

app.config_from_object('django.conf:settings', namespace=CELERY_SETTINGS_NAMESPACE)

app.autodiscover_tasks()