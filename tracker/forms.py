"""
Forms for Customer, Loan, and Staff Management.
"""
import re
from django import forms
from django.contrib.auth.models import User
from .models import Customer, Loan, UserProfile


class CustomerForm(forms.ModelForm):
    """Form to add or edit a Customer profile with mandatory KYC documents."""
    class Meta:
        model = Customer
        fields = ['name', 'phone', 'email', 'address', 'pan_card_doc', 'aadhaar_card_doc', 'utility_bill_doc']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Enter full name', 'data-i18n-ph': 'ph_name'}),
            'phone': forms.TextInput(attrs={
                'type': 'tel', 'class': 'form-control', 'placeholder': '10-digit phone number',
                'data-i18n-ph': 'ph_phone', 'maxlength': '10', 'pattern': '[0-9]{10}',
                'inputmode': 'numeric', 'oninput': "this.value=this.value.replace(/[^0-9]/g,'').slice(0,10)",
                'title': 'Enter a valid 10-digit phone number',
            }),
            'email': forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'Email address (optional)', 'data-i18n-ph': 'ph_email'}),
            'address': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Full address', 'data-i18n-ph': 'ph_address'}),
            'pan_card_doc': forms.FileInput(attrs={'class': 'form-control', 'accept': 'image/*,.pdf'}),
            'aadhaar_card_doc': forms.FileInput(attrs={'class': 'form-control', 'accept': 'image/*,.pdf'}),
            'utility_bill_doc': forms.FileInput(attrs={'class': 'form-control', 'accept': 'image/*,.pdf'}),
        }
        labels = {
            'pan_card_doc': 'PAN Card (Mandatory)',
            'aadhaar_card_doc': 'Aadhaar Card (Mandatory)',
            'utility_bill_doc': 'Recent Utility Bill (Electricity, water, or piped gas within 2–3 months)',
        }

    def clean_phone(self):
        phone = re.sub(r'\D', '', self.cleaned_data.get('phone', ''))
        if len(phone) == 12 and phone.startswith('91'):
            phone = phone[2:]
        if not re.fullmatch(r'\d{10}', phone):
            raise forms.ValidationError('Please enter a valid 10-digit phone number.')
        return phone


class LoanForm(forms.ModelForm):
    """Form to create a loan for an EXISTING customer."""
    customer = forms.ModelChoiceField(
        queryset=Customer.objects.all(),
        widget=forms.Select(attrs={'class': 'form-control', 'id': 'id_customer_select'}),
        empty_label='— Select Existing Customer —'
    )

    class Meta:
        model = Loan
        fields = [
            'customer', 'gross_principal', 'net_proceeds', 'interest_rate',
            'frequency', 'installment_amount', 'installment_count', 'start_date', 'assigned_staff', 'status'
        ]
        widgets = {
            'gross_principal': forms.NumberInput(attrs={
                'class': 'form-control', 'min': '100', 'max': '100000', 'step': '100',
                'id': 'id_gross_principal', 'placeholder': '10000',
                'oninput': 'calcThavanai()'
            }),
            'net_proceeds': forms.NumberInput(attrs={
                'class': 'form-control', 'min': '100', 'max': '100000', 'step': '100',
                'id': 'id_net_proceeds', 'placeholder': '8000',
                'style': 'font-weight:700;color:var(--teal);',
                'oninput': 'calcThavanaiFromNet()'
            }),
            'interest_rate': forms.HiddenInput(attrs={'id': 'id_interest_rate'}),
            'frequency': forms.Select(attrs={'class': 'form-control', 'id': 'id_frequency', 'onchange': 'calcThavanai()'}),
            'installment_amount': forms.NumberInput(attrs={
                'class': 'form-control', 'min': '100', 'max': '100000', 'step': '10',
                'id': 'id_installment_amount', 'placeholder': '100',
                'oninput': 'calcThavanai()'
            }),
            'installment_count': forms.HiddenInput(attrs={'id': 'id_installment_count'}),
            'start_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'assigned_staff': forms.Select(attrs={'class': 'form-control'}),
            'status': forms.Select(attrs={'class': 'form-control'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['assigned_staff'].queryset = User.objects.filter(profile__role='employee')
        self.fields['assigned_staff'].required = False
        self.fields['assigned_staff'].empty_label = 'None (Unassigned)'
        self.fields['net_proceeds'].required = True
        self.fields['interest_rate'].required = False
        self.fields['installment_count'].required = False
        self.fields['installment_amount'].required = True
        if not self.is_bound:
            if self.instance.pk and self.instance.installment_amount:
                self.initial['installment_amount'] = int(round(float(self.instance.installment_amount)))
            else:
                self.initial.setdefault('installment_amount', 100)
        if not self.instance.pk:
            self.fields.pop('status', None)

    def clean(self):
        cleaned_data = super().clean()
        gross = cleaned_data.get('gross_principal')
        net = cleaned_data.get('net_proceeds')

        if gross is not None:
            if gross <= 0:
                self.add_error('gross_principal', 'Gross Principal must be greater than 0.')
            elif gross > 100000:
                self.add_error('gross_principal', 'Gross Principal cannot exceed ₹1,00,000.')

        if gross and net:
            max_net = round(float(gross) * 0.95, 2)
            if float(net) > max_net:
                self.add_error(
                    'net_proceeds',
                    f'Cash Disbursed cannot exceed 95% of Gross Principal (max ₹{max_net:,.0f}; minimum 5% upfront interest).'
                )
            else:
                from decimal import Decimal, ROUND_HALF_UP
                upfront = Decimal(gross) - Decimal(net)
                rate = ((upfront / Decimal(gross)) * Decimal('100')).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
                cleaned_data['interest_rate'] = rate

        inst_amt = cleaned_data.get('installment_amount')
        if gross and inst_amt is not None:
            if float(inst_amt) < 100:
                self.add_error('installment_amount', 'Per Installment Amount must be at least ₹100.')
            elif float(inst_amt) > float(gross):
                self.add_error('installment_amount', f'Per Installment Amount cannot exceed Gross Principal (₹{float(gross):,.0f}).')
            else:
                import math
                count = max(1, min(365, math.ceil(float(gross) / float(inst_amt))))
                cleaned_data['installment_count'] = count
        elif not cleaned_data.get('installment_count'):
            cleaned_data['installment_count'] = 100
        return cleaned_data


class StaffForm(forms.Form):
    """Form to add a new staff member."""
    name = forms.CharField(
        max_length=100,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Full name', 'data-i18n-ph': 'ph_staff_name'})
    )
    phone = forms.CharField(
        max_length=15, required=False,
        widget=forms.TextInput(attrs={
            'type': 'tel', 'class': 'form-control', 'placeholder': '10-digit phone number',
            'data-i18n-ph': 'ph_phone', 'maxlength': '10', 'pattern': '[0-9]{10}',
            'inputmode': 'numeric', 'oninput': "this.value=this.value.replace(/[^0-9]/g,'').slice(0,10)",
        })
    )
    email = forms.EmailField(
        required=False,
        widget=forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'Email address', 'data-i18n-ph': 'ph_email'})
    )
    username = forms.CharField(
        max_length=30,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Username for login', 'data-i18n-ph': 'ph_username'})
    )
    password = forms.CharField(
        min_length=4,
        widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': 'Password', 'data-i18n-ph': 'ph_password'})
    )
    can_issue_loan = forms.BooleanField(
        required=False, initial=True,
        widget=forms.CheckboxInput(attrs={'style': 'width:18px;height:18px;accent-color:var(--teal);'})
    )

    def clean_username(self):
        username = self.cleaned_data['username']
        if User.objects.filter(username=username).exists():
            raise forms.ValidationError('This username is already taken.')
        return username


class StaffEditForm(forms.Form):
    """Form to edit an existing staff member."""
    name = forms.CharField(max_length=100, widget=forms.TextInput(attrs={'class': 'form-control'}))
    phone = forms.CharField(max_length=15, required=False, widget=forms.TextInput(attrs={'class': 'form-control'}))
    email = forms.EmailField(required=False, widget=forms.EmailInput(attrs={'class': 'form-control'}))
    username = forms.CharField(max_length=30, widget=forms.TextInput(attrs={'class': 'form-control'}))
    password = forms.CharField(required=False, min_length=4, widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': 'Leave blank to keep unchanged'}))
    can_issue_loan = forms.BooleanField(
        required=False, initial=True,
        widget=forms.CheckboxInput(attrs={'style': 'width:18px;height:18px;accent-color:var(--teal);'})
    )

    def __init__(self, *args, user_id=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user_id = user_id

    def clean_username(self):
        username = self.cleaned_data['username']
        qs = User.objects.filter(username=username)
        if self.user_id:
            qs = qs.exclude(pk=self.user_id)
        if qs.exists():
            raise forms.ValidationError('This username is already taken.')
        return username
