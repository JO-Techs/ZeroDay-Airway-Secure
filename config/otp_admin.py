from django_otp.admin import OTPAdminSite


class AirwaysOTPAdminSite(OTPAdminSite):
    name = "admin"
    login_template = "admin/login.html"
