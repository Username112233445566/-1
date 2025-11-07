from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth import login
from django.contrib import messages
from django.db.models import Sum, Count
from django.utils import timezone
from datetime import datetime, timedelta
import json
from .models import Category, Transaction, Goal
import json
from decimal import Decimal

class DecimalEncoder(json.JSONEncoder):
    def default(self, obj):
        if isinstance(obj, Decimal):
            return float(obj)
        return super(DecimalEncoder, self).default(obj)

def register(request):
    if request.method == 'POST':
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, 'Регистрация прошла успешно! Добро пожаловать!')
            return redirect('dashboard')
        else:
            messages.error(request, 'Пожалуйста, исправьте ошибки в форме.')
    else:
        form = UserCreationForm()

    return render(request, 'registration/register.html', {'form': form})


@login_required
def dashboard(request):
    user = request.user

    today = timezone.now().date()
    first_day = today.replace(day=1)

    monthly_income = Transaction.objects.filter(
        user=user,
        category__type='income',
        date__gte=first_day
    ).aggregate(Sum('amount'))['amount__sum'] or 0

    monthly_expenses = Transaction.objects.filter(
        user=user,
        category__type='expense',
        date__gte=first_day
    ).aggregate(Sum('amount'))['amount__sum'] or 0

    monthly_income_float = float(monthly_income)
    monthly_expenses_float = float(monthly_expenses)
    monthly_balance_float = monthly_income_float - monthly_expenses_float

    recent_transactions = Transaction.objects.filter(user=user).order_by('-date')[:5]

    active_goals = Goal.objects.filter(user=user, is_completed=False)

    chart_data = get_chart_data(user)

    context = {
        'monthly_income': monthly_income,
        'monthly_expenses': monthly_expenses,
        'monthly_balance': monthly_income - monthly_expenses,
        'monthly_income_float': monthly_income_float,
        'monthly_expenses_float': monthly_expenses_float,
        'monthly_balance_float': monthly_balance_float,
        'recent_transactions': recent_transactions,
        'active_goals': active_goals,
        'chart_data': json.dumps(chart_data, default=decimal_default),
    }

    return render(request, 'mybudget/dashboard.html', context)

@login_required
def transaction_list(request):
    transactions = Transaction.objects.filter(user=request.user).order_by('-date')

    category_filter = request.GET.get('category')
    type_filter = request.GET.get('type')
    date_from = request.GET.get('date_from')
    date_to = request.GET.get('date_to')

    if category_filter:
        transactions = transactions.filter(category_id=category_filter)
    if type_filter:
        transactions = transactions.filter(category__type=type_filter)
    if date_from:
        transactions = transactions.filter(date__gte=date_from)
    if date_to:
        transactions = transactions.filter(date__lte=date_to)

    categories = Category.objects.filter(user=request.user)

    context = {
        'transactions': transactions,
        'categories': categories,
    }
    return render(request, 'mybudget/transaction_list.html', context)


@login_required
def add_transaction(request):
    if request.method == 'POST':
        try:
            category = Category.objects.get(id=request.POST['category'], user=request.user)
            transaction = Transaction(
                user=request.user,
                amount=request.POST['amount'],
                category=category,
                date=request.POST['date'],
                description=request.POST.get('description', '')
            )
            transaction.save()
            messages.success(request, 'Транзакция успешно добавлена!')
            return redirect('transaction_list')
        except Exception as e:
            messages.error(request, f'Ошибка при добавлении транзакции: {str(e)}')

    categories = Category.objects.filter(user=request.user)
    context = {
        'categories': categories,
        'default_date': timezone.now().strftime('%Y-%m-%d')
    }
    return render(request, 'mybudget/transaction_form.html', context)


@login_required
def edit_transaction(request, transaction_id):
    transaction = get_object_or_404(Transaction, id=transaction_id, user=request.user)

    if request.method == 'POST':
        try:
            transaction.amount = request.POST['amount']
            transaction.category = Category.objects.get(id=request.POST['category'], user=request.user)
            transaction.date = request.POST['date']
            transaction.description = request.POST.get('description', '')
            transaction.save()
            messages.success(request, 'Транзакция успешно обновлена!')
            return redirect('transaction_list')
        except Exception as e:
            messages.error(request, f'Ошибка при обновлении транзакции: {str(e)}')

    categories = Category.objects.filter(user=request.user)
    context = {
        'transaction': transaction,
        'categories': categories,
        'default_date': timezone.now().strftime('%Y-%m-%d')
    }
    return render(request, 'mybudget/transaction_form.html', context)

@login_required
def delete_transaction(request, transaction_id):
    transaction = get_object_or_404(Transaction, id=transaction_id, user=request.user)

    if request.method == 'POST':
        transaction.delete()
        messages.success(request, 'Транзакция успешно удалена!')
        return redirect('transaction_list')

    return render(request, 'mybudget/transaction_confirm_delete.html', {'transaction': transaction})


@login_required
def category_list(request):
    if request.method == 'POST':
        try:
            category = Category(
                user=request.user,
                name=request.POST['name'],
                type=request.POST['type'],
                color=request.POST.get('color', '#3498db')
            )
            category.save()
            messages.success(request, 'Категория успешно добавлена!')
            return redirect('category_list')
        except Exception as e:
            messages.error(request, f'Ошибка при добавлении категории: {str(e)}')

    categories = Category.objects.filter(user=request.user)
    context = {
        'categories': categories,
    }
    return render(request, 'mybudget/category_list.html', context)


@login_required
def goal_list(request):
    if request.method == 'POST':
        try:
            target_amount = Decimal(request.POST['target_amount'])
            current_amount = Decimal(request.POST.get('current_amount', 0))

            goal = Goal(
                user=request.user,
                name=request.POST['name'],
                target_amount=target_amount,
                current_amount=current_amount,
                deadline=request.POST.get('deadline') or None
            )
            goal.save()
            messages.success(request, 'Цель успешно добавлена!')
            return redirect('goal_list')
        except Exception as e:
            messages.error(request, f'Ошибка при добавлении цели: {str(e)}')

    goals = Goal.objects.filter(user=request.user)
    context = {
        'goals': goals,
    }
    return render(request, 'mybudget/goal_list.html', context)


@login_required
def update_goal_progress(request, goal_id):
    goal = get_object_or_404(Goal, id=goal_id, user=request.user)

    if request.method == 'POST':
        try:
            current_amount_str = request.POST.get('current_amount', '0')

            if not current_amount_str:
                messages.error(request, 'Поле "Текущая сумма" не может быть пустым')
                return redirect('goal_list')

            try:
                current_amount = Decimal(current_amount_str)
            except (ValueError, InvalidOperation):
                messages.error(request, 'Некорректное значение суммы')
                return redirect('goal_list')

            if current_amount < 0:
                messages.error(request, 'Сумма не может быть отрицательной')
                return redirect('goal_list')

            goal.current_amount = current_amount

            if goal.current_amount >= goal.target_amount:
                goal.is_completed = True
                messages.success(request, f'Поздравляем! Цель "{goal.name}" достигнута! 🎉')
            else:
                goal.is_completed = False
                messages.success(request, 'Прогресс цели обновлен!')

            goal.save()

        except Exception as e:
            messages.error(request, f'Ошибка: {str(e)}')

    return redirect('goal_list')


def get_chart_data(user):
    today = timezone.now().date()
    first_day = today.replace(day=1)

    expenses_by_category = Transaction.objects.filter(
        user=user,
        category__type='expense',
        date__gte=first_day
    ).values('category__name').annotate(total=Sum('amount')).order_by('-total')

    expenses_data = []
    for item in expenses_by_category:
        expenses_data.append({
            'category__name': item['category__name'],
            'total': float(item['total'])
        })

    weekly_data = []
    for i in range(4):
        week_start = today - timedelta(days=today.weekday() + 7 * i)
        week_end = week_start + timedelta(days=6)

        week_income = Transaction.objects.filter(
            user=user,
            category__type='income',
            date__range=[week_start, week_end]
        ).aggregate(Sum('amount'))['amount__sum'] or 0

        week_expenses = Transaction.objects.filter(
            user=user,
            category__type='expense',
            date__range=[week_start, week_end]
        ).aggregate(Sum('amount'))['amount__sum'] or 0

        weekly_data.append({
            'week': f"{week_start.strftime('%d.%m')}-{week_end.strftime('%d.%m')}",
            'income': float(week_income),
            'expenses': float(week_expenses)
        })

    return {
        'expenses_by_category': expenses_data,
        'weekly_data': list(reversed(weekly_data)),
    }

def decimal_default(obj):
    if isinstance(obj, Decimal):
        return float(obj)
    raise TypeError(f"Object of type {obj.__class__.__name__} is not JSON serializable")