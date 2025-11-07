# admin.py
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.models import User
from .models import Category, Transaction, Goal, Report


# Inline для отображения связанных объектов
class CategoryInline(admin.TabularInline):
    model = Category
    extra = 0
    fields = ['name', 'type', 'color']
    readonly_fields = ['name', 'type', 'color']


class TransactionInline(admin.TabularInline):
    model = Transaction
    extra = 0
    fields = ['amount', 'category', 'date', 'description']
    readonly_fields = ['amount', 'category', 'date', 'description']


class GoalInline(admin.TabularInline):
    model = Goal
    extra = 0
    fields = ['name', 'target_amount', 'current_amount', 'progress_percentage', 'is_completed']
    readonly_fields = ['progress_percentage']


# Кастомизация UserAdmin для отображения связанных объектов
class CustomUserAdmin(UserAdmin):
    list_display = ['username', 'email', 'first_name', 'last_name', 'date_joined', 'transaction_count']
    list_filter = ['is_staff', 'is_superuser', 'is_active', 'date_joined']
    inlines = [CategoryInline, TransactionInline, GoalInline]

    def transaction_count(self, obj):
        return obj.transaction_set.count()

    transaction_count.short_description = 'Кол-во транзакций'


# Category Admin
@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ['name', 'user', 'type', 'color', 'transaction_count']
    list_filter = ['type', 'user']
    search_fields = ['name', 'user__username']
    list_editable = ['color']

    def transaction_count(self, obj):
        return obj.transaction_set.count()

    transaction_count.short_description = 'Кол-во транзакций'

    # Автозаполнение для пользователя (если создаем из админки)
    def get_form(self, request, obj=None, **kwargs):
        form = super().get_form(request, obj, **kwargs)
        if not request.user.is_superuser:
            form.base_fields['user'].queryset = User.objects.filter(id=request.user.id)
        return form


# Transaction Admin
@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display = ['user', 'amount', 'category', 'date', 'description_short', 'created_at']
    list_filter = ['category__type', 'category', 'user', 'date']
    search_fields = ['description', 'user__username', 'category__name']
    date_hierarchy = 'date'
    readonly_fields = ['created_at']

    def description_short(self, obj):
        return obj.description[:50] + '...' if len(obj.description) > 50 else obj.description

    description_short.short_description = 'Описание'

    # Группировка полей в форме редактирования
    fieldsets = (
        ('Основная информация', {
            'fields': ('user', 'amount', 'category', 'date')
        }),
        ('Дополнительно', {
            'fields': ('description', 'created_at'),
            'classes': ('collapse',)
        }),
    )

    def get_form(self, request, obj=None, **kwargs):
        form = super().get_form(request, obj, **kwargs)
        if not request.user.is_superuser:
            form.base_fields['user'].queryset = User.objects.filter(id=request.user.id)
            form.base_fields['category'].queryset = Category.objects.filter(user=request.user)
        return form


# Goal Admin
@admin.register(Goal)
class GoalAdmin(admin.ModelAdmin):
    list_display = ['name', 'user', 'target_amount', 'current_amount', 'progress_bar', 'deadline', 'is_completed']
    list_filter = ['is_completed', 'user', 'deadline']
    search_fields = ['name', 'user__username']
    readonly_fields = ['created_at', 'progress_percentage_display']
    list_editable = ['current_amount', 'is_completed']

    def progress_bar(self, obj):
        percentage = obj.progress_percentage()
        color = 'success' if percentage >= 100 else 'info' if percentage >= 50 else 'warning'
        return f"""
        <div style="width: 100px; background: #e9ecef; border-radius: 5px;">
            <div style="width: {min(percentage, 100)}%; background: var(--bs-{color}); 
                       height: 20px; border-radius: 5px; text-align: center; color: white; 
                       font-size: 12px; line-height: 20px;">
                {percentage:.1f}%
            </div>
        </div>
        """

    progress_bar.short_description = 'Прогресс'
    progress_bar.allow_tags = True

    def progress_percentage_display(self, obj):
        return f"{obj.progress_percentage():.1f}%"

    progress_percentage_display.short_description = 'Процент выполнения'

    fieldsets = (
        ('Основная информация', {
            'fields': ('user', 'name', 'target_amount', 'current_amount')
        }),
        ('Детали', {
            'fields': ('deadline', 'is_completed', 'progress_percentage_display')
        }),
        ('Системные', {
            'fields': ('created_at',),
            'classes': ('collapse',)
        }),
    )

    def get_form(self, request, obj=None, **kwargs):
        form = super().get_form(request, obj, **kwargs)
        if not request.user.is_superuser:
            form.base_fields['user'].queryset = User.objects.filter(id=request.user.id)
        return form


# Report Admin
@admin.register(Report)
class ReportAdmin(admin.ModelAdmin):
    list_display = ['user', 'period', 'start_date', 'end_date', 'total_income', 'total_expenses', 'balance_display']
    list_filter = ['period', 'user']
    search_fields = ['user__username']
    readonly_fields = ['created_at', 'balance_display']
    date_hierarchy = 'start_date'

    def balance_display(self, obj):
        balance = obj.balance()
        color = 'success' if balance >= 0 else 'danger'
        return f'<span style="color: var(--bs-{color})">{balance}</span>'

    balance_display.short_description = 'Баланс'
    balance_display.allow_tags = True

    fieldsets = (
        ('Параметры отчета', {
            'fields': ('user', 'period', 'start_date', 'end_date')
        }),
        ('Финансовые итоги', {
            'fields': ('total_income', 'total_expenses', 'balance_display')
        }),
        ('Системные', {
            'fields': ('created_at',),
            'classes': ('collapse',)
        }),
    )

    def get_form(self, request, obj=None, **kwargs):
        form = super().get_form(request, obj, **kwargs)
        if not request.user.is_superuser:
            form.base_fields['user'].queryset = User.objects.filter(id=request.user.id)
        return form


# Действия для админки
def mark_goals_completed(modeladmin, request, queryset):
    queryset.update(is_completed=True)


mark_goals_completed.short_description = "Отметить выбранные цели как выполненные"


def mark_goals_incompleted(modeladmin, request, queryset):
    queryset.update(is_completed=False)


mark_goals_incompleted.short_description = "Отметить выбранные цели как не выполненные"

# Перерегистрируем UserAdmin
admin.site.unregister(User)
admin.site.register(User, CustomUserAdmin)

# Добавляем действия к GoalAdmin
GoalAdmin.actions = [mark_goals_completed, mark_goals_incompleted]