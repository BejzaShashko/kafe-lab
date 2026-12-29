from django import forms
from django.contrib.auth import authenticate
from django.contrib.auth.forms import BaseUserCreationForm

from .models import User


REQUIRED = "Ова поле е задолжително."
DUPLICATE_EMAIL = "Оваа е-пошта е веќе регистрирана."
EMAIL_ERRORS = {"required": REQUIRED, "invalid": "Внеси валидна е-пошта."}
PROFILE_LABELS = {
    "first_name": "Име", "last_name": "Презиме", "phone": "Телефон",
    "address": "Адреса", "city": "Град",
}
AUTOCOMPLETE = {
    "first_name": "given-name", "last_name": "family-name", "phone": "tel",
    "address": "street-address", "city": "address-level2", "email": "email",
}


def configure_fields(form):
    for key, field in form.fields.items():
        field.error_messages["required"] = REQUIRED
        field.error_messages["max_length"] = "Внесениот текст е предолг."
        if key in AUTOCOMPLETE:
            field.widget.attrs["autocomplete"] = AUTOCOMPLETE[key]
        if key in ("first_name", "last_name"):
            field.required = True


class RegisterForm(BaseUserCreationForm):
    error_messages = {"password_mismatch": "Лозинките не се совпаѓаат."}

    class Meta:
        model = User
        fields = ("first_name", "last_name", "email")
        labels = {**PROFILE_LABELS, "email": "Е-пошта"}
        error_messages = {"email": {**EMAIL_ERRORS, "unique": DUPLICATE_EMAIL}}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        configure_fields(self)
        self.fields["email"].widget.attrs.pop("autofocus", None)
        self.fields["password1"].label = "Лозинка"
        self.fields["password2"].label = "Потврди ја лозинката"
        self.fields["password1"].help_text = "Најмалку 8 знаци. Не користи само бројки."
        self.fields["password2"].help_text = ""

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError(DUPLICATE_EMAIL)
        return email

    def validate_password_for_user(self, user, password_field_name="password2"):
        super().validate_password_for_user(user, password_field_name)
        translations = {
            "password_too_short": "Лозинката мора да има најмалку 8 знаци.",
            "password_too_similar": "Лозинката е премногу слична на личните податоци.",
            "password_too_common": "Избери лозинка што поретко се користи.",
            "password_entirely_numeric": "Лозинката не смее да содржи само бројки.",
        }
        for error in self.errors.as_data().get(password_field_name, []):
            if error.code in translations:
                error.message = translations[error.code]


class LoginForm(forms.Form):
    email = forms.EmailField(
        label="Е-пошта", max_length=254, error_messages=EMAIL_ERRORS,
        widget=forms.EmailInput(attrs={"autocomplete": "username"}),
    )
    password = forms.CharField(
        label="Лозинка", strip=False, error_messages={"required": REQUIRED},
        widget=forms.PasswordInput(attrs={"autocomplete": "current-password"}),
    )

    def __init__(self, request, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.request = request

    def clean(self):
        data = super().clean()
        if "email" in data and "password" in data:
            self.user = authenticate(
                self.request, email=data["email"], password=data["password"]
            )
            if self.user is None:
                raise forms.ValidationError("Неточна е-пошта или лозинка.")
        return data


class ProfileForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ("first_name", "last_name", "phone", "address", "city")
        labels = PROFILE_LABELS
        widgets = {"phone": forms.TextInput(attrs={"type": "tel"})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        configure_fields(self)

    def clean_phone(self):
        return validate_phone(self.cleaned_data["phone"])


def validate_phone(phone):
    digits = phone.replace(" ", "").replace("-", "").removeprefix("+")
    if phone and not (digits.isdecimal() and 7 <= len(digits) <= 15):
        raise forms.ValidationError("Внеси валиден телефонски број.")
    return phone


class DeliveryForm(forms.Form):
    recipient = forms.CharField(label="Име и презиме", max_length=301)
    phone = forms.CharField(
        label="Телефон", max_length=32, validators=[validate_phone],
        widget=forms.TextInput(attrs={"type": "tel", "placeholder": "07X XXX XXX"}),
    )
    address = forms.CharField(label="Адреса", max_length=255)
    city = forms.CharField(label="Град", max_length=100)
    postal_code = forms.RegexField(
        label="Поштенски број", regex=r"^[0-9]{4}$",
        error_messages={"invalid": "Внеси поштенски број од четири цифри."},
        widget=forms.TextInput(attrs={"inputmode": "numeric", "autocomplete": "postal-code"}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        configure_fields(self)
        self.fields["recipient"].widget.attrs["autocomplete"] = "name"
