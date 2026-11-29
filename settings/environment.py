import os 

from decouple import AutoConfig

ENV_ID_KEY = 'BLOG_ENV_ID'
DEFAULT_ENV_ID = 'local'
SETTINGS_MODULE_TEMPLATE = 'settings.env.{env_id}'
SETTINGS_DIR = os.path.dirname(os.path.abspath(__file__))

def set_settings_module() -> None:
    config = AutoConfig(search_path=SETTINGS_DIR)
    env_id = config(ENV_ID_KEY, default=DEFAULT_ENV_ID)
    os.environ.setdefault(
        'DJANGO_SETTINGS_MODULE',
        SETTINGS_MODULE_TEMPLATE.format(env_id=env_id),
    )