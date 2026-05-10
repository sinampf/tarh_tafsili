from PIL import Image
from io import BytesIO
from django.core.files.base import ContentFile
import os


def compress_image(image, quality=70, max_width=1200):
    """
    فشرده‌سازی خودکار عکس‌های آپلودی

    Args:
        image: فایل تصویری آپلودی
        quality: کیفیت خروجی (1-100، پیشفرض 70)
        max_width: حداکثر عرض مجاز (پیشفرض 1200 پیکسل)

    Returns:
        ContentFile: فایل فشرده شده
    """
    try:
        # باز کردن تصویر
        img = Image.open(image)

        # تبدیل به RGB اگر RGBA بود (برای حذف شفافیت)
        if img.mode == 'RGBA':
            img = img.convert('RGB')

        # کاهش ابعاد اگر خیلی بزرگ بود
        if img.width > max_width:
            ratio = max_width / img.width
            new_height = int(img.height * ratio)
            img = img.resize((max_width, new_height), Image.Resampling.LANCZOS)

        # ذخیره در حافظه با فشرده‌سازی
        output = BytesIO()
        img.save(output, format='JPEG', quality=quality, optimize=True)
        output.seek(0)

        # تغییر نام فایل به .jpg
        name = os.path.splitext(image.name)[0] + '.jpg'

        return ContentFile(output.read(), name)

    except Exception as e:
        print(f"⚠️ خطا در فشرده‌سازی عکس: {e}")
        return image  # برگردوندن فایل اصلی در صورت خطا