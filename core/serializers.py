from rest_framework import serializers
from django.contrib.auth import get_user_model
from .models import (
    CustomerProfile, ArtisanProfile, ArtisanCertificate,
    ArtisanGuarantor, ServiceCategory, JobRequest,
    JobRequestPhoto, Quote, Job, Payment, Review,
    PortfolioItem, TermsAndConditions, UserAgreement
)

User = get_user_model()


class UserRegistrationSerializer(serializers.ModelSerializer):
    password  = serializers.CharField(write_only=True, min_length=8)
    password2 = serializers.CharField(write_only=True, label="Confirm Password")

    class Meta:
        model  = User
        fields = ["id", "username", "phone_number", "user_type", "password", "password2"]

    def validate(self, data):
        if data["password"] != data["password2"]:
            raise serializers.ValidationError({"password": "Passwords do not match."})
        return data

    def create(self, validated_data):
        validated_data.pop("password2")
        password = validated_data.pop("password")
        user = User(**validated_data)
        user.set_password(password)
        user.save()
        return user


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model  = User
        fields = ["id", "username", "phone_number", "user_type", "is_phone_verified"]


class ServiceCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model  = ServiceCategory
        fields = ["id", "name", "icon", "is_active"]


class CustomerProfileSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)
    class Meta:
        model  = CustomerProfile
        fields = ["id", "user", "default_address", "latitude", "longitude", "profile_photo"]


class CustomerRegistrationSerializer(serializers.ModelSerializer):
    class Meta:
        model  = CustomerProfile
        fields = ["default_address", "latitude", "longitude", "profile_photo"]


class ArtisanCertificateSerializer(serializers.ModelSerializer):
    class Meta:
        model  = ArtisanCertificate
        fields = ["id", "certificate_file", "issuing_institution", "date_issued", "uploaded_at"]


class ArtisanGuarantorSerializer(serializers.ModelSerializer):
    class Meta:
        model  = ArtisanGuarantor
        fields = ["id", "guarantor_name", "guarantor_phone", "guarantor_relationship", "is_confirmed"]


class ArtisanProfileSerializer(serializers.ModelSerializer):
    user         = UserSerializer(read_only=True)
    categories   = ServiceCategorySerializer(many=True, read_only=True)
    certificates = ArtisanCertificateSerializer(many=True, read_only=True)
    class Meta:
        model  = ArtisanProfile
        fields = [
            "id", "user", "categories", "bio", "years_of_experience",
            "verification_status", "verification_type",
            "average_rating", "completed_jobs_count",
            "is_available", "subscription_tier",
            "certificates", "created_at"
        ]


class ArtisanRegistrationSerializer(serializers.ModelSerializer):
    class Meta:
        model  = ArtisanProfile
        fields = ["bio", "years_of_experience", "latitude", "longitude",
                  "bank_name", "bank_account_number", "bank_code"]


class JobRequestPhotoSerializer(serializers.ModelSerializer):
    class Meta:
        model  = JobRequestPhoto
        fields = ["id", "photo", "uploaded_at"]


class JobRequestSerializer(serializers.ModelSerializer):
    current_state_photos = JobRequestPhotoSerializer(many=True, read_only=True)
    category             = ServiceCategorySerializer(read_only=True)
    category_id          = serializers.PrimaryKeyRelatedField(
        queryset=ServiceCategory.objects.all(), source="category", write_only=True
    )
    class Meta:
        model  = JobRequest
        fields = [
            "id", "category", "category_id", "description",
            "address_text", "area_label", "latitude", "longitude",
            "budget_min", "budget_max",
            "reference_photo", "reference_note",
            "status", "created_at", "current_state_photos",
        ]
        read_only_fields = ["status", "created_at"]


class QuoteSerializer(serializers.ModelSerializer):
    artisan_name   = serializers.CharField(source="artisan.user.username", read_only=True)
    artisan_rating = serializers.DecimalField(
        source="artisan.average_rating", max_digits=3, decimal_places=2, read_only=True
    )
    class Meta:
        model  = Quote
        fields = [
            "id", "job_request", "artisan", "artisan_name", "artisan_rating",
            "scope_of_work", "materials_needed",
            "labour_cost", "materials_cost", "quoted_price",
            "estimated_duration_hours", "estimated_duration_days",
            "availability", "custom_start_date",
            "has_warranty", "warranty_days",
            "additional_notes", "status", "created_at",
        ]
        read_only_fields = ["artisan", "artisan_name", "artisan_rating", "status", "created_at"]


class JobSerializer(serializers.ModelSerializer):
    artisan_name        = serializers.CharField(source="accepted_quote.artisan.user.username", read_only=True)
    customer_name       = serializers.CharField(source="job_request.customer.user.username", read_only=True)
    maps_link           = serializers.CharField(read_only=True)
    destination_address = serializers.CharField(read_only=True)
    quoted_price        = serializers.DecimalField(source="accepted_quote.quoted_price", max_digits=10, decimal_places=2, read_only=True)
    category_name       = serializers.CharField(source="job_request.category.name", read_only=True)
    job_description     = serializers.CharField(source="job_request.description", read_only=True)
    area_label          = serializers.CharField(source="job_request.area_label", read_only=True)

    class Meta:
        model  = Job
        fields = [
            "id", "artisan_name", "customer_name",
            "status", "maps_link", "destination_address",
            "quoted_price", "category_name",
            "job_description", "area_label",
            "started_at", "work_done_at", "completed_at",
        ]
        read_only_fields = [
            "artisan_name", "customer_name", "maps_link",
            "destination_address", "quoted_price", "category_name",
            "job_description", "area_label",
        ]


class ReviewSerializer(serializers.ModelSerializer):
    customer_name = serializers.CharField(source="customer.user.username", read_only=True)
    class Meta:
        model  = Review
        fields = ["id", "customer_name", "rating", "comment", "created_at"]
        read_only_fields = ["customer_name", "created_at"]

    def validate_rating(self, value):
        if value < 1 or value > 5:
            raise serializers.ValidationError("Rating must be between 1 and 5.")
        return value


class PortfolioItemSerializer(serializers.ModelSerializer):
    linked_review = ReviewSerializer(read_only=True)
    class Meta:
        model  = PortfolioItem
        fields = [
            "id", "category", "after_photo",
            "customer_confirmed", "is_featured",
            "linked_review", "created_at"
        ]


class TermsAndConditionsSerializer(serializers.ModelSerializer):
    class Meta:
        model  = TermsAndConditions
        fields = ["id", "version", "content", "user_type", "effective_date"]


class UserAgreementSerializer(serializers.ModelSerializer):
    class Meta:
        model  = UserAgreement
        fields = ["id", "terms", "agreed_at"]
        read_only_fields = ["agreed_at"]