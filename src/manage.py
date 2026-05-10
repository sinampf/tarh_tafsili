#!/usr/bin/env python
"""Django's command-line utility for administrative tasks."""
import os
import sys


def clear_all_sessions():
    """پاک کردن تمام سشن‌های فعال در هنگام استارت سرور (فقط در حالت DEBUG)"""
    try:
        # تنظیمات Django رو load کن
        os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
        import django
        django.setup()

        from django.contrib.sessions.models import Session
        from django.conf import settings


        if settings.DEBUG:
            count = Session.objects.count()
            if count > 0:
                Session.objects.all().delete()
                print(f"✅ {count} سشن قدیمی پاک شد. (ریستart سرور)")
            else:
                print("✅ هیچ سشن قدیمیای وجود نداشت.")
    except Exception as e:
        print(f"⚠️ خطا در پاک کردن سشن‌ها: {e}")


def main():
    """Run administrative tasks."""
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')


    if 'runserver' in sys.argv:
        clear_all_sessions()

    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "Couldn't import Django. Are you sure it's installed and "
            "available on your PYTHONPATH environment variable? Did you "
            "forget to activate a virtual environment?"
        ) from exc
    execute_from_command_line(sys.argv)


if __name__ == '__main__':
    main()