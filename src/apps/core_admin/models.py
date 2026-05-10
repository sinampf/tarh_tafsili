# ========== ایمپورت‌های استاندارد ==========
import os
import uuid
from io import BytesIO

# ========== ایمپورت‌های Django ==========
from django.db import models
from django.contrib.auth.models import User
from django.core.files.base import ContentFile
from django.contrib.gis.db import models as gis_models

# ========== ایمپورت‌های شخص ثالث ==========
from PIL import Image


# ========== تابع فشرده‌سازی عکس ==========
def compress_image(image, quality=70, max_width=1200):
    """فشرده‌سازی خودکار عکس‌های آپلودی"""
    try:
        img = Image.open(image)

        if img.mode == 'RGBA':
            img = img.convert('RGB')

        if img.width > max_width:
            ratio = max_width / img.width
            new_height = int(img.height * ratio)
            img = img.resize((max_width, new_height), Image.Resampling.LANCZOS)

        output = BytesIO()
        img.save(output, format='JPEG', quality=quality, optimize=True)
        output.seek(0)

        name = os.path.splitext(image.name)[0] + '.jpg'
        return ContentFile(output.read(), name)
    except Exception as e:
        print(f"⚠️ خطا در فشرده‌سازی عکس: {e}")
        return image


class Project(models.Model):
    """پروژه نقشه‌برداری"""
    name = models.CharField(max_length=200, verbose_name="نام پروژه")
    description = models.TextField(blank=True, verbose_name="توضیحات")
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='projects', db_index=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    is_active = models.BooleanField(default=True, db_index=True)

    def __str__(self):
        return self.name

    class Meta:
        verbose_name = "پروژه"
        verbose_name_plural = "پروژه‌ها"


class Feature(models.Model):
    """قطعه/عارضه مکانی"""
    STATUS_CHOICES = [
        ('draft', 'پیش‌نویس'),
        ('submitted', 'ثبت شده'),
        ('approved', 'تأیید شده'),
        ('rejected', 'رد شده'),
    ]

    feature_id = models.UUIDField(default=uuid.uuid4, editable=False, unique=True, db_index=True)
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='features', db_index=True)
    operator = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='features', db_index=True)

    # اطلاعات مکانی با PostGIS
    location = gis_models.PointField(srid=4326, verbose_name="موقعیت مکانی", null=True, blank=True)

    # اطلاعات توصیفی
    land_use = models.CharField(max_length=100, blank=True, verbose_name="کاربری اراضی")
    area_sqm = models.FloatField(null=True, blank=True, verbose_name="مساحت (متر مربع)")
    owner_name = models.CharField(max_length=200, blank=True, verbose_name="نام مالک")
    address = models.TextField(blank=True, verbose_name="آدرس")
    description = models.TextField(blank=True, verbose_name="توضیحات")

    # وضعیت
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='submitted', db_index=True)

    # زمان
    recorded_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    # عکس
    photo = models.ImageField(upload_to='features/', blank=True, null=True)

    # نظر کارشناس
    review_note = models.TextField(blank=True, verbose_name="نظر کارشناس")
    reviewed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name='reviewed_features', db_index=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)

    def save(self, *args, **kwargs):
        # فشرده‌سازی عکس قبل از ذخیره
        if self.photo:
            self.photo = compress_image(self.photo)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.feature_id} - {self.project.name}"

    class Meta:
        verbose_name = "قطعه"
        verbose_name_plural = "قطعات"
        ordering = ['-recorded_at']


class FeatureAttachment(models.Model):
    """فایل‌های ضمیمه قطعه (عکس‌های بیشتر)"""
    feature = models.ForeignKey(Feature, on_delete=models.CASCADE, related_name='attachments', db_index=True)
    file = models.FileField(upload_to='feature_files/')
    uploaded_at = models.DateTimeField(auto_now_add=True)
    description = models.CharField(max_length=200, blank=True)

    def __str__(self):
        return f"{self.feature.feature_id} - {self.uploaded_at}"

    class Meta:
        verbose_name = "ضمیمه قطعه"
        verbose_name_plural = "ضمیمه‌های قطعات"


class OperatorProfile(models.Model):
    """پروفایل اپراتور"""
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='operator_profile', db_index=True)
    national_id = models.CharField(max_length=10, blank=True, verbose_name="شماره شناسنامه")
    personal_code = models.CharField(max_length=20, blank=True, verbose_name="شماره پرسنلی")
    phone = models.CharField(max_length=11, blank=True, verbose_name="شماره موبایل")
    email = models.EmailField(blank=True, verbose_name="ایمیل")
    profile_picture = models.ImageField(upload_to='operator_profiles/', blank=True, null=True,
                                        verbose_name="عکس پروفایل")
    address = models.TextField(blank=True, verbose_name="آدرس")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def save(self, *args, **kwargs):
        if self.profile_picture:
            self.profile_picture = compress_image(self.profile_picture, quality=80, max_width=500)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"پروفایل {self.user.username}"

    class Meta:
        verbose_name = "پروفایل اپراتور"
        verbose_name_plural = "پروفایل اپراتورها"


class ProjectPlan(models.Model):
    """مدل اصلی برای طرح‌های اپراتور (با گردش کار)"""
    PLAN_TYPES = [
        ('tafsili', 'طرح تفصیلی / جامع'),
        ('momayezi', 'ممیزی املاک'),
    ]

    STATUS_CHOICES = [
        ('pending', 'در انتظار بررسی'),
        ('approved', 'تأیید شده'),
        ('rejected', 'رد شده'),
        ('revised', 'نیاز به اصلاح'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    plan_type = models.CharField(max_length=20, choices=PLAN_TYPES, verbose_name="نوع طرح", db_index=True)
    operator = models.ForeignKey(User, on_delete=models.CASCADE, related_name='submitted_plans',
                                 verbose_name="اپراتور", db_index=True)
    expert = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True,
                               related_name='reviewed_plans', verbose_name="کارشناس", db_index=True)

    # اطلاعات مشترک
    title = models.CharField(max_length=200, verbose_name="عنوان پروژه")
    description = models.TextField(blank=True, verbose_name="توضیحات")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    # وضعیت
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending', db_index=True)
    expert_note = models.TextField(blank=True, verbose_name="نظر کارشناس")
    revision_count = models.IntegerField(default=0, verbose_name="تعداد دفعات اصلاح")

    # اطلاعات نهایی
    is_final = models.BooleanField(default=False, verbose_name="ثبت نهایی در دیتابیس", db_index=True)
    final_data = models.JSONField(default=dict, blank=True, verbose_name="داده‌های نهایی")

    def __str__(self):
        return f"{self.get_plan_type_display()} - {self.title} - {self.get_status_display()}"

    class Meta:
        verbose_name = "طرح پروژه"
        verbose_name_plural = "طرح‌های پروژه"
        ordering = ['-created_at']


class TafsiliPlanData(models.Model):
    """داده‌های طرح تفصیلی/جامع"""
    plan = models.OneToOneField(ProjectPlan, on_delete=models.CASCADE, related_name='tafsili_plan', db_index=True)

    # اطلاعات پایه
    parcel_code = models.CharField('کد شناسه قطعه', max_length=50, blank=True, null=True, db_index=True)
    zone_code = models.CharField('کد منطقه', max_length=50, blank=True, null=True, db_index=True)
    land_use_type = models.CharField('نوع کاربری اراضی', max_length=100, blank=True, null=True)
    neighborhood = models.CharField('نام محله', max_length=100, blank=True, null=True)
    detailed_use = models.TextField('کاربری تفصیلی', blank=True, null=True)

    # اطلاعات شهری
    street_name = models.CharField('نام معبر', max_length=200, blank=True, null=True)
    street_width = models.FloatField('عرض معبر (متر)', blank=True, null=True)
    ownership_type = models.CharField('نوع مالکیت', max_length=50, blank=True, null=True)
    land_area = models.FloatField('مساحت عرصه (متر مربع)', blank=True, null=True)

    # اطلاعات ساختمانی
    density = models.FloatField('تراکم ساختمانی', blank=True, null=True)
    floor_limit = models.IntegerField('حداکثر طبقات مجاز', blank=True, null=True)
    built_area = models.FloatField('مساحت اعیانی (متر مربع)', blank=True, null=True)
    building_age = models.CharField('قدمت بنا', max_length=50, blank=True, null=True)
    facade_type = models.CharField('نوع نما', max_length=50, blank=True, null=True)
    material_type = models.CharField('مصالح ساختمانی', max_length=50, blank=True, null=True)
    building_quality = models.CharField('کیفیت ابنیه', max_length=50, blank=True, null=True)
    functional_level = models.CharField('سطح عملکردی', max_length=50, blank=True, null=True)
    floor_count = models.IntegerField('تعداد طبقات', blank=True, null=True)
    occupancy_rate = models.FloatField('سطح اشغال (%)', blank=True, null=True)
    building_status = models.CharField('وضعیت ساخت', max_length=50, blank=True, null=True)

    # اطلاعات کاربری
    upper_floor_use = models.CharField('کاربری طبقات بالای همکف', max_length=100, blank=True, null=True)
    ground_floor_use = models.CharField('کاربری همکف', max_length=100, blank=True, null=True)
    dominant_use = models.CharField('انواع کاربری (غالب)', max_length=100, blank=True, null=True)

    # موقعیت مکانی
    location = gis_models.PointField(srid=4326, null=True, blank=True, verbose_name="موقعیت مکانی")

    # عکس
    photo = models.ImageField('عکس', upload_to='tafsili_plans/', blank=True, null=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def save(self, *args, **kwargs):
        if self.photo:
            self.photo = compress_image(self.photo)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"طرح تفصیلی - {self.plan.title}"


class FinalTafsiliData(models.Model):
    """داده‌های نهایی طرح تفصیلی - پس از تأیید کارشناس"""
    plan = models.OneToOneField(ProjectPlan, on_delete=models.CASCADE, related_name='final_tafsili', db_index=True)

    zone_code = models.CharField('کد منطقه', max_length=50, blank=True, null=True, db_index=True)
    land_use_type = models.CharField('نوع کاربری اراضی', max_length=100, blank=True, null=True)
    neighborhood = models.CharField('نام محله', max_length=100, blank=True, null=True)
    detailed_use = models.TextField('کاربری تفصیلی', blank=True, null=True)
    street_name = models.CharField('نام معبر', max_length=200, blank=True, null=True)
    street_width = models.FloatField('عرض معبر (متر)', null=True, blank=True)
    ownership_type = models.CharField('نوع مالکیت', max_length=50, blank=True, null=True)
    land_area = models.FloatField('مساحت عرصه (متر مربع)', null=True, blank=True)
    density = models.FloatField('تراکم ساختمانی', null=True, blank=True)
    floor_limit = models.IntegerField('حداکثر طبقات', null=True, blank=True)
    built_area = models.FloatField('مساحت اعیانی (متر مربع)', null=True, blank=True)
    building_age = models.CharField('قدمت بنا', max_length=50, blank=True, null=True)
    facade_type = models.CharField('نوع نما', max_length=100, blank=True, null=True)
    material_type = models.CharField('مصالح ساختمانی', max_length=100, blank=True, null=True)
    building_quality = models.CharField('کیفیت ابنیه', max_length=50, blank=True, null=True)
    functional_level = models.CharField('سطح عملکردی', max_length=100, blank=True, null=True)
    parcel_code = models.CharField('کد پلاک', max_length=50, blank=True, null=True, db_index=True)
    floor_count = models.IntegerField('تعداد طبقات', null=True, blank=True)
    occupancy_rate = models.FloatField('سطح اشغال (%)', null=True, blank=True)
    building_status = models.CharField('وضعیت ساخت', max_length=50, blank=True, null=True)
    upper_floor_use = models.CharField('کاربری طبقات بالای همکف', max_length=100, blank=True, null=True)
    ground_floor_use = models.CharField('کاربری همکف', max_length=100, blank=True, null=True)
    dominant_use = models.CharField('انواع کاربری (غالب)', max_length=100, blank=True, null=True)
    description = models.TextField('توضیحات', blank=True, null=True)
    photo = models.ImageField('عکس', upload_to='final_tafsili/', blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    location = gis_models.PointField(srid=4326, null=True, blank=True, verbose_name="موقعیت مکانی")
    latitude = models.DecimalField('عرض جغرافیایی', max_digits=10, decimal_places=7, null=True, blank=True)
    longitude = models.DecimalField('طول جغرافیایی', max_digits=10, decimal_places=7, null=True, blank=True)

    def save(self, *args, **kwargs):
        if self.photo:
            self.photo = compress_image(self.photo)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"نهایی - {self.plan.title}"


class MomayeziPlanData(models.Model):
    """داده‌های ممیزی املاک (مرتبط با گردش کار)"""
    OWNERSHIP_CHOICES = [
        ('private', 'خصوصی'),
        ('public', 'دولتی'),
        ('endowment', 'وقف'),
        ('joint', 'مشاع'),
    ]

    BUILDING_TYPE_CHOICES = [
        ('residential', 'مسکونی'),
        ('commercial', 'تجاری'),
        ('office', 'اداری'),
        ('industrial', 'صنعتی'),
        ('mixed', 'مختلط'),
    ]

    plan = models.OneToOneField(ProjectPlan, on_delete=models.CASCADE, related_name='momayezi_plan', db_index=True)
    parcel_code = models.CharField(max_length=50, verbose_name="کد پلاک", db_index=True)
    ownership_type = models.CharField(max_length=50, choices=OWNERSHIP_CHOICES, verbose_name="نوع مالکیت")
    owner_name = models.CharField(max_length=200, verbose_name="نام مالک")
    building_type = models.CharField(max_length=50, choices=BUILDING_TYPE_CHOICES, verbose_name="نوع بنا")
    area = models.FloatField(verbose_name="مساحت (متر مربع)")
    construction_year = models.IntegerField(verbose_name="سال ساخت")
    is_licensed = models.BooleanField(default=False, verbose_name="دارای پروانه ساخت")
    attachment = models.FileField(upload_to='momayezi_plans/', blank=True, null=True, verbose_name="فایل پیوست")

    def __str__(self):
        return f"ممیزی املاک - {self.plan.title}"


class PlanRevisionHistory(models.Model):
    """تاریخچه اصلاحات طرح‌ها"""
    plan = models.ForeignKey(ProjectPlan, on_delete=models.CASCADE, related_name='revisions', db_index=True)
    revision_number = models.IntegerField(verbose_name="شماره اصلاح")
    operator_data = models.JSONField(default=dict, verbose_name="داده‌های ارسالی اپراتور")
    expert_note = models.TextField(verbose_name="نظر کارشناس")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    def __str__(self):
        return f"اصلاح {self.revision_number} - {self.plan.title}"

    class Meta:
        verbose_name = "تاریخچه اصلاح طرح"
        verbose_name_plural = "تاریخچه اصلاحات طرح‌ها"
        ordering = ['-created_at']


# ==================== FinalMomayeziData ====================
class FinalMomayeziData(models.Model):
    """داده‌های نهایی ممیزی املاک - پس از تأیید کارشناس"""
    plan = models.OneToOneField(ProjectPlan, on_delete=models.CASCADE, related_name='final_momayezi', db_index=True)
    parcel_code = models.CharField(max_length=50, verbose_name="کد پلاک", db_index=True)
    ownership_type = models.CharField(max_length=50, verbose_name="نوع مالکیت")
    owner_name = models.CharField(max_length=200, verbose_name="نام مالک")
    building_type = models.CharField(max_length=50, verbose_name="نوع بنا")
    area = models.FloatField(verbose_name="مساحت (متر مربع)")
    construction_year = models.IntegerField(verbose_name="سال ساخت")
    is_licensed = models.BooleanField(default=False, verbose_name="دارای پروانه ساخت")
    attachment = models.FileField(upload_to='final/momayezi/', blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    def __str__(self):
        return f"نهایی - {self.plan.title}"

    class Meta:
        verbose_name = "داده نهایی ممیزی املاک"
        verbose_name_plural = "داده‌های نهایی ممیزی املاک"
        ordering = ['-created_at']


class MomayeziData(models.Model):
    """داده‌های طرح موضوعی (قدیمی - برای سازگاری)"""
    operator = models.ForeignKey(User, on_delete=models.CASCADE, related_name='momayezi_data', db_index=True)
    subject = models.CharField(max_length=200, verbose_name="موضوع پروژه")
    description = models.TextField(verbose_name="توضیحات تکمیلی")
    attachment = models.FileField(upload_to='momayezi_files/', blank=True, null=True, verbose_name="فایل پیوست")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    def __str__(self):
        return f"{self.subject} - {self.operator.username}"

    class Meta:
        verbose_name = "داده طرح موضوعی"
        verbose_name_plural = "داده‌های طرح موضوعی"
        ordering = ['-created_at']


class UserProfile(models.Model):
    """پروفایل کاربران"""
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile', db_index=True)
    avatar = models.ImageField(upload_to='avatars/', null=True, blank=True, verbose_name="عکس پروفایل")
    phone = models.CharField(max_length=15, null=True, blank=True, verbose_name="تلفن همراه")
    bio = models.TextField(null=True, blank=True, verbose_name="بیوگرافی")
    address = models.TextField(null=True, blank=True, verbose_name="آدرس")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def save(self, *args, **kwargs):
        if self.avatar:
            self.avatar = compress_image(self.avatar, quality=80, max_width=500)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"پروفایل {self.user.username}"

    class Meta:
        verbose_name = "پروفایل کاربر"
        verbose_name_plural = "پروفایل کاربران"