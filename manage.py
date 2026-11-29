#!/usr/bin/env python
import sys

from settings.environment import set_settings_module

def main() -> None:
    set_settings_module()
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "Couldn`t import Django. Is it installed and is the virtual "
            'environment activated?'
        ) from exc 
    execute_from_command_line(sys.argv)

if __name__=='__main__':
    main()
