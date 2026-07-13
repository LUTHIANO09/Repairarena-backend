from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from .models import (
    User, CustomerProfile, ArtisanProfile,
    ArtisanCertificate, ArtisanGuarantor,
    ServiceCategory, JobRequest, JobRequestPhoto,
    Quote, Job, Payment, Review,
    PortfolioItem, Dispute,
    TermsAndConditions, UserAgreement,
    ArtisanProfileEditHistory,
)


# --- USER ---
@admin.register(User)
class UserAdmin(BaseUserAdmin):
    # What columns show in the user list
    list_display  = ("username", "phone_number", "user_type", "is_phone_verified", "date_joined")
    list_filter   = ("user_type", "is_phone_verified")
    search_fields = ("username", "phone_number")
    # Add our custom fields to the edit form
    fieldsets = BaseUserAdmin.fieldsets + (
        ("RepairArenaNG Info", {"fields": ("phone_number", "user_type", "is_phone_verified")}),
    )


# --- PROFILES ---
@admin.register(CustomerProfile)
class CustomerProfileAdmin(admin.ModelAdmin):
    list_display  = ("user", "default_address", "latitude", "longitude")
    search_fields = ("user__username", "default_address")


@admin.register(ArtisanProfile)
class ArtisanProfileAdmin(admin.ModelAdmin):
    list_display  = ("user", "verification_status", "verification_type", "average_rating", "is_available")
    list_filter   = ("verification_status", "verification_type", "is_available")
    search_fields = ("user__username",)


# --- VERIFICATION DOCS ---
@admin.register(ArtisanCertificate)
class ArtisanCertificateAdmin(admin.ModelAdmin):
    list_display  = ("artisan", "issuing_institution", "date_issued", "uploaded_at")
    search_fields = ("artisan__user__username", "issuing_institution")


@admin.register(ArtisanGuarantor)
class ArtisanGuarantorAdmin(admin.ModelAdmin):
    list_display  = ("artisan", "guarantor_name", "guarantor_phone", "is_confirmed")
    list_filter   = ("is_confirmed",)


# --- SERVICE CATEGORIES ---
@admin.register(ServiceCategory)
class ServiceCategoryAdmin(admin.ModelAdmin):
    list_display  = ("name", "is_active")
    list_filter   = ("is_active",)


# --- JOB REQUESTS ---
@admin.register(JobRequest)
class JobRequestAdmin(admin.ModelAdmin):
    list_display  = ("id", "customer", "category", "area_label", "status", "created_at")
    list_filter   = ("status", "category")
    search_fields = ("customer__user__username", "address_text", "description")


@admin.register(JobRequestPhoto)
class JobRequestPhotoAdmin(admin.ModelAdmin):
    list_display = ("job_request", "uploaded_at")


# --- QUOTES ---
@admin.register(Quote)
class QuoteAdmin(admin.ModelAdmin):
    list_display  = ("artisan", "job_request", "quoted_price", "status", "created_at")
    list_filter   = ("status",)
    search_fields = ("artisan__user__username",)


# --- JOBS ---
@admin.register(Job)
class JobAdmin(admin.ModelAdmin):
    list_display  = ("id", "artisan", "customer", "status", "started_at", "completed_at")
    list_filter   = ("status",)


# --- PAYMENTS ---
@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display  = ("job", "amount", "commission_amount", "artisan_payout_amount", "status", "payment_method")
    list_filter   = ("status", "payment_method")
    search_fields = ("paystack_reference",)


# --- REVIEWS ---
@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display  = ("artisan", "customer", "rating", "created_at")
    list_filter   = ("rating",)


# --- PORTFOLIO ---
@admin.register(PortfolioItem)
class PortfolioItemAdmin(admin.ModelAdmin):
    list_display  = ("artisan", "job", "customer_confirmed", "is_featured", "created_at")
    list_filter   = ("customer_confirmed", "is_featured")


# --- DISPUTES ---
@admin.register(Dispute)
class DisputeAdmin(admin.ModelAdmin):
    list_display  = ("job", "raised_by", "status", "created_at")
    list_filter   = ("status",)


# --- TERMS ---
@admin.register(TermsAndConditions)
class TermsAdmin(admin.ModelAdmin):
    list_display  = ("version", "user_type", "effective_date", "is_active")
    list_filter   = ("user_type", "is_active")


@admin.register(UserAgreement)
class UserAgreementAdmin(admin.ModelAdmin):
    list_display  = ("user", "terms", "agreed_at", "ip_address")

# --- PROFILE EDIT HISTORY ---
@admin.register(ArtisanProfileEditHistory)
class ArtisanProfileEditHistoryAdmin(admin.ModelAdmin):
    list_display  = ("artisan", "field_name", "old_value", "new_value", "edited_at", "ip_address")
    list_filter   = ("field_name",)
    search_fields = ("artisan__user__username", "field_name")
    readonly_fields = ("artisan", "edited_by", "field_name", "old_value", "new_value", "edited_at", "ip_address")

    def has_add_permission(self, request):
        return False  # history is auto-generated, never manually added

    def has_delete_permission(self, request, obj=None):
        return False  # history cannot be deleted