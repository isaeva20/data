from typing import Any
from django.shortcuts import redirect
from django.contrib.auth.views import LoginView
from django.contrib.auth.mixins import UserPassesTestMixin, LoginRequiredMixin
from django.contrib import messages
from django.db.models import Q
from django.db.models.deletion import ProtectedError
from django.urls import reverse_lazy

from django.views.generic import ListView, CreateView, UpdateView, DeleteView


from .forms import ProductForm, OrderForm, OrderItemFormSet
from .models import Role, Product, Order


def user_role(user):
    if not user.is_authenticated:
        return ''
    return user.role.name if user.role else ''

class UserLoginView(LoginView):
    template_name = 'core/login.html'
    redirect_authenticated_user = True

class RoleRequiredMixin(UserPassesTestMixin):
    allowed_roles = ()

    def test_func(self):
        return user_role(self.request.user) in self.allowed_roles

class AdminRequiredMixin(RoleRequiredMixin):
    allowed_roles = (Role.ADMIN,)

class ManagerOrAdminMixin(RoleRequiredMixin):
    allowed_roles = (Role.MANAGER, Role.ADMIN)

class ProductListView(ListView):
    model = Product
    template_name = 'core/product_list.html'
    context_object_name = 'products'

    def get_queryset(self):
        queryset = Product.objects.select_related('supplier', 'manufacturer', 'category')
        if user_role(self.request.user) not in (Role.MANAGER, Role.ADMIN):
            return queryset
        
        search = self.request.GET.get('search', '')
        if search:
            queryset = queryset.filter(
                Q(article__icontains=search)
                | Q(name__icontains=search)
                | Q(supplier__name__icontains=search)
                | Q(manufacturer__name__icontains=search)
                | Q(category__name__icontains=search)
                | Q(description__icontains=search)
            )
        
        discount_range = self.request.GET.get('discount_range')
        if discount_range == '0_11':
            queryset = queryset.filter(discount__gte=0, discount__lte=11)
        elif discount_range == '11_15':
            queryset = queryset.filter(discount__gt=11, discount__lte=15)
        elif discount_range == '15_30':
            queryset = queryset.filter(discount__gt=15, discount__lte=30)
        
        sort_fields = []
        sort_map = {
            'sort_quantity': 'quantity',
            'sort_price': 'price',
            'sort_discount': 'discount',
        }
        for param, field_name in sort_map.items():
            direction = self.request.GET.get(param)
            if direction == 'asc':
                sort_fields.append(field_name)
            elif direction == 'desc':
                sort_fields.append(f'-{field_name}')
        if sort_fields:
            queryset = queryset.order_by(*sort_fields)
        return queryset

    def get_context_data(self, **kwargs: Any):
        context = super().get_context_data(**kwargs)
        context['can_use_filters'] = user_role(self.request.user) in (Role.MANAGER, Role.ADMIN)
        context['can_edit_products'] = user_role(self.request.user) == Role.ADMIN
        context['current'] = self.request.GET
        return context
    
class ProductCreateView(AdminRequiredMixin, CreateView):
    model = Product
    form_class = ProductForm
    template_name = 'core/product_form.html'
    success_url = reverse_lazy('product_list')

    def form_valid(self, form):
        messages.success(self.request, 'Товар успешно добавлен')
        return super().form_valid(form)
    
class ProductUpdateView(AdminRequiredMixin, UpdateView):
    model = Product
    form_class = ProductForm
    template_name = 'core/product_form.html'
    success_url = reverse_lazy('product_list')

    def form_valid(self, form):
        messages.success(self.request, 'Товар успешно обновлен')
        return super().form_valid(form)
    def form_invalid(self, form):
        print("Форма НЕ валидна!")
        print("Ошибки:", form.errors)
        messages.error(self.request, f'Ошибка: {form.errors}')
        return super().form_invalid(form)
    
class ProductDeleteView(AdminRequiredMixin, DeleteView):
    model = Product
    template_name = 'core/confirm_delete.html'
    success_url = reverse_lazy('product_list')

    def form_valid(self, form):
        try:
            response = super().form_valid(form)
        except ProtectedError:
            messages.error(self.request, 'Товар нельзя удалить так как он находится в заказе')
            return redirect(self.success_url)
        messages.success(self.request, 'Товар успешно удален')
        return response

class OrderListView(ManagerOrAdminMixin, LoginRequiredMixin, ListView):
    model = Order
    template_name = 'core/order_list.html'
    context_object_name = 'orders'

    def get_queryset(self):
        return Order.objects.select_related('pickup_point', 'user').prefetch_related(
            'items__product'
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['can_edit_orders'] = user_role(self.request.user) == Role.ADMIN
        return context
    
class OrderFormsetMixin(AdminRequiredMixin):
    model = Order
    form_class = OrderForm
    template_name = 'core/order_form.html'
    success_url = reverse_lazy('order_list')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        if self.request.POST:
            context['formset'] = OrderItemFormSet(self.request.POST, instance=self.object)
        else:
            context['formset'] = OrderItemFormSet(instance=self.object)
        return context

    def form_valid(self, form):
        context = self.get_context_data()
        formset = context['formset']
        if not formset.is_valid():
            return self.form_invalid(form)
        self.object = form.save()
        formset.instance = self.object
        formset.save()
        messages.success(self.request, 'Заказ сохранен')
        return redirect(self.success_url)
    
class OrderCreateView(OrderFormsetMixin, CreateView):
    def get(self, request, *args, **kwargs):
        self.object = None
        return super().get(request, *args, **kwargs)
    
    def post(self, request, *args, **kwargs):
        self.object = None
        return super().post(request, *args, **kwargs)
    
class OrderUpdateView(OrderFormsetMixin, UpdateView):
    pass

class OrderDeleteView(AdminRequiredMixin, DeleteView):
    model = Order
    template_name = 'core/confirm_delete.html'
    success_url = reverse_lazy('order_list')

    def form_valid(self, form):
        messages.success(self.request, 'Заказ успешно удален')
        return super().form_valid(form)