from django.db import models
from django.contrib.auth.models import AbstractUser
from decimal import Decimal
from PIL import Image

class Role(models.Model):
    ADMIN = 'admin'
    MANAGER = 'manager'
    CLIENT = 'client'

    ROLE_CHOICES = [
        (ADMIN, 'Администратор'),
        (MANAGER, 'Менеджер'),
        (CLIENT, 'Клиент'),
    ]

    name = models.CharField(max_length=30, choices=ROLE_CHOICES, unique=True)

    def __str__(self) -> str:
        return self.name

class User(AbstractUser):
    full_name = models.CharField(max_length=255)
    role = models.ForeignKey(Role, on_delete=models.SET_NULL, null=True, blank=True)

class PickupPoint(models.Model):
    address = models.TextField()

    def __str__(self) -> str:
        return self.address
    
class Supplier(models.Model):
    name = models.CharField(max_length=200, unique=True)

    def __str__(self) -> str:
        return self.name
    
class Manufacturer(models.Model):
    name = models.CharField(max_length=200, unique=True)

    def __str__(self) -> str:
        return self.name


class Category(models.Model):
    name = models.CharField(max_length=200, unique=True)

    def __str__(self) -> str:
        return self.name

class Product(models.Model):
    article = models.CharField(max_length=50, unique=True)
    name = models.CharField(max_length=255)
    unit = models.CharField(max_length=20, default='шт.')
    supplier = models.ForeignKey(Supplier, on_delete=models.PROTECT)
    manufacturer = models.ForeignKey(Manufacturer, on_delete=models.PROTECT)
    category = models.ForeignKey(Category, on_delete=models.PROTECT)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    discount = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    quantity = models.PositiveIntegerField(default=0)
    description = models.TextField()
    photo = models.ImageField(upload_to='products/', null=True, blank=True)

    def __str__(self):
        return f'{self.article} - {self.name}'

    @property
    def final_price(self):
        price = Decimal(str(self.price))
        discount = Decimal(str(self.discount or 0))
        if not discount:
            return price
        return price * (Decimal("1") - discount / Decimal("100"))
    
    def save(self, *args, **kwargs):
        old_photo = None
        if self.pk:
            old_photo = Product.objects.filter(pk=self.pk).values_list('photo', flat=True).first()
        # if self.photo:
        #     img = Image.open(self.photo)
        #     if img.width > 300 or img.height > 200:
        #         img.thumbnail((300, 200))
        #         # Сохраняем изменённое изображение
        #         from io import BytesIO
        #         output = BytesIO()
        #         img.save(output, format=img.format)
        #         output.seek(0)
        #         self.photo.save(self.photo.name, output, save=False)
        super().save(*args, **kwargs)
        if old_photo and self.photo and old_photo != self.photo.name:
            self.photo.storage.delete(old_photo)
    
    def delete(self, *args, **kwargs):
        photo_name = self.photo.name if self.photo else None
        storage = self.photo.storage if self.photo else None
        result = super().delete(*args, **kwargs)
        if photo_name and storage:
            storage.delete(photo_name)
        return result
    
class Order(models.Model):
    STATUS_NEW = 'new'
    STATUS_DONE = 'done'

    STATUS_CHOICES = [
        (STATUS_NEW, 'Новый'),
        (STATUS_DONE, 'Завершен'),
    ]

    order_date = models.DateField()
    delivery_date = models.DateField()
    pickup_point = models.ForeignKey(PickupPoint, on_delete=models.PROTECT)
    pickup_code = models.PositiveIntegerField()
    client_name = models.CharField(max_length=255)
    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default=STATUS_NEW)
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)

    @property
    def articles_summary(self):
        items = self.items.select_related('product')
        return ', '.join(f"{item.product.article}, {item.count}" for item in items)
    
    @property
    def total_price(self):
        return sum(item.total_price for item in self.items.select_related('product'))


class OrderItem(models.Model):
    order = models.ForeignKey(Order, related_name='items', on_delete=models.CASCADE)
    product = models.ForeignKey(Product, on_delete=models.PROTECT)
    count = models.PositiveIntegerField(default=0)

    @property
    def total_price(self):
        return self.product.final_price * self.count