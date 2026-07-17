from django.utils import timezone
from django.shortcuts import get_object_or_404
from rest_framework import status, generics, permissions
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from rest_framework.authtoken.models import Token
from django.contrib.auth import authenticate, get_user_model

from .models import (
    CustomerProfile, ArtisanProfile, ArtisanCertificate,
    ArtisanGuarantor, ServiceCategory, JobRequest,
    JobRequestPhoto, Quote, Job, Review,
    PortfolioItem, TermsAndConditions, UserAgreement
)
from .serializers import (
    UserRegistrationSerializer, UserSerializer,
    CustomerProfileSerializer, CustomerRegistrationSerializer,
    ArtisanProfileSerializer, ArtisanRegistrationSerializer,
    ArtisanCertificateSerializer, ArtisanGuarantorSerializer,
    ServiceCategorySerializer, JobRequestSerializer,
    JobRequestPhotoSerializer, QuoteSerializer,
    JobSerializer, ReviewSerializer,
    PortfolioItemSerializer, TermsAndConditionsSerializer,
    UserAgreementSerializer
)

User = get_user_model()


# ---------------------------------------------------------------------------
# 1. AUTH — REGISTER & LOGIN
# ---------------------------------------------------------------------------

@api_view(["POST"])
@permission_classes([permissions.AllowAny])
def register(request):
    """
    Step 1 of sign-up: create the User account.
    After this, the frontend will show the Terms & Conditions modal.
    Then call /api/auth/agree-terms/ to record acceptance.
    Then call /api/profile/customer/ or /api/profile/artisan/ to complete profile.
    """
    serializer = UserRegistrationSerializer(data=request.data)
    if serializer.is_valid():
        user  = serializer.save()
        token = Token.objects.create(user=user)
        return Response({
            "message": "Account created successfully.",
            "token":   token.key,
            "user":    UserSerializer(user).data
        }, status=status.HTTP_201_CREATED)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

@api_view(["GET"])
def artisan_active_jobs(request):
    """
    Returns all jobs where this artisan's quote was accepted.
    Used by the artisan to track their active and past jobs.
    """
    artisan = get_object_or_404(ArtisanProfile, user=request.user)
    jobs = Job.objects.filter(
        accepted_quote__artisan=artisan
    ).order_by("-job_request__created_at")
    return Response(JobSerializer(jobs, many=True).data)

@api_view(["POST"])
@permission_classes([permissions.AllowAny])
def login(request):
    """
    Log in with username + password.
    Returns an auth token the frontend stores and sends with every request.
    """
    username = request.data.get("username")
    password = request.data.get("password")

    if not username or not password:
        return Response(
            {"error": "Username and password are required."},
            status=status.HTTP_400_BAD_REQUEST
        )

    user = authenticate(username=username, password=password)
    if not user:
        return Response(
            {"error": "Invalid credentials. Please check your username and password."},
            status=status.HTTP_401_UNAUTHORIZED
        )

    token, _ = Token.objects.get_or_create(user=user)
    return Response({
        "message": "Login successful.",
        "token":   token.key,
        "user":    UserSerializer(user).data
    })


@api_view(["POST"])
@permission_classes([permissions.AllowAny])
def logout(request):
    """Delete the user's token — effectively logs them out."""
    try:
        request.user.auth_token.delete()
    except Exception:
        pass
    return Response({"message": "Logged out successfully."})


# ---------------------------------------------------------------------------
# 2. TERMS & CONDITIONS
# ---------------------------------------------------------------------------

@api_view(["GET"])
@permission_classes([permissions.AllowAny])
def get_active_terms(request):
    """
    Returns the active Terms & Conditions.
    Called by the frontend to display the T&C modal at sign-up.
    """
    user_type = request.query_params.get("user_type", "both")
    terms = TermsAndConditions.objects.filter(
        is_active=True,
        user_type__in=[user_type, "both"]
    ).order_by("-effective_date").first()

    if not terms:
        return Response(
            {"error": "No active terms found."},
            status=status.HTTP_404_NOT_FOUND
        )
    return Response(TermsAndConditionsSerializer(terms).data)


@api_view(["POST"])
def agree_to_terms(request):
    """
    Records that the logged-in user has agreed to the current Terms.
    Called after the user ticks the checkbox in the T&C modal.
    """
    terms_id = request.data.get("terms_id")
    terms    = get_object_or_404(TermsAndConditions, id=terms_id)

    # Get real IP address
    ip = request.META.get("HTTP_X_FORWARDED_FOR")
    if ip:
        ip = ip.split(",")[0]
    else:
        ip = request.META.get("REMOTE_ADDR")

    agreement, created = UserAgreement.objects.get_or_create(
        user=request.user, terms=terms,
        defaults={"ip_address": ip}
    )
    return Response({
        "message": "Terms accepted successfully.",
        "agreed_at": agreement.agreed_at
    })


# ---------------------------------------------------------------------------
# 3. CUSTOMER PROFILE
# ---------------------------------------------------------------------------

@api_view(["POST"])
def create_customer_profile(request):
    """
    Called after registration to save the customer's address and location.
    This captures the default_address used as a pre-fill when posting jobs.
    """
    if hasattr(request.user, "customer_profile"):
        return Response(
            {"error": "Customer profile already exists."},
            status=status.HTTP_400_BAD_REQUEST
        )
    serializer = CustomerRegistrationSerializer(data=request.data)
    if serializer.is_valid():
        serializer.save(user=request.user)
        return Response({
            "message": "Customer profile created.",
            "profile": serializer.data
        }, status=status.HTTP_201_CREATED)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(["GET", "PUT"])
def customer_profile(request):
    """Get or update the logged-in customer's profile."""
    profile = get_object_or_404(CustomerProfile, user=request.user)
    if request.method == "GET":
        return Response(CustomerProfileSerializer(profile).data)
    serializer = CustomerRegistrationSerializer(profile, data=request.data, partial=True)
    if serializer.is_valid():
        serializer.save()
        return Response({"message": "Profile updated.", "profile": serializer.data})
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


# ---------------------------------------------------------------------------
# 4. ARTISAN PROFILE
# ---------------------------------------------------------------------------

@api_view(["POST"])
def create_artisan_profile(request):
    """Called after registration to set up the artisan's profile."""
    if hasattr(request.user, "artisan_profile"):
        return Response(
            {"error": "Artisan profile already exists."},
            status=status.HTTP_400_BAD_REQUEST
        )
    serializer = ArtisanRegistrationSerializer(data=request.data)
    if serializer.is_valid():
        serializer.save(user=request.user)
        return Response({
            "message": "Artisan profile created. Pending verification.",
            "profile": serializer.data
        }, status=status.HTTP_201_CREATED)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(["GET", "PUT"])
def artisan_profile(request):
    """Get or update the logged-in artisan's own profile. Every change is logged."""
    profile = get_object_or_404(ArtisanProfile, user=request.user)

    if request.method == "GET":
        return Response(ArtisanProfileSerializer(profile).data)

    # PUT — update profile and log every changed field
    serializer = ArtisanRegistrationSerializer(profile, data=request.data, partial=True)
    if serializer.is_valid():
        # Get IP address
        ip = request.META.get("HTTP_X_FORWARDED_FOR")
        if ip:
            ip = ip.split(",")[0]
        else:
            ip = request.META.get("REMOTE_ADDR")

        # Track which fields changed before saving
        tracked_fields = ["bio", "years_of_experience", "bank_name", "bank_account_number", "bank_code"]
        for field in tracked_fields:
            if field in serializer.validated_data:
                old_val = str(getattr(profile, field) or "")
                new_val = str(serializer.validated_data[field] or "")
                if old_val != new_val:
                    from .models import ArtisanProfileEditHistory
                    ArtisanProfileEditHistory.objects.create(
                        artisan=profile,
                        edited_by=request.user,
                        field_name=field,
                        old_value=old_val,
                        new_value=new_val,
                        ip_address=ip,
                    )

        serializer.save()
        return Response({
            "message": "Profile updated successfully.",
            "profile": ArtisanProfileSerializer(profile).data
        })
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

@api_view(["GET"])
@permission_classes([permissions.AllowAny])
def public_artisan_profile(request, pk):
    """
    Public artisan profile page — visible to anyone.
    Shows verified status, rating, categories, and portfolio.
    """
    profile   = get_object_or_404(ArtisanProfile, pk=pk, verification_status="approved")
    portfolio = PortfolioItem.objects.filter(artisan=profile, customer_confirmed=True)
    return Response({
        "profile":   ArtisanProfileSerializer(profile).data,
        "portfolio": PortfolioItemSerializer(portfolio, many=True).data
    })


@api_view(["POST"])
def toggle_availability(request):
    """Artisan goes online or offline — like an Uber driver."""
    profile = get_object_or_404(ArtisanProfile, user=request.user)
    profile.is_available = not profile.is_available
    profile.save()
    state = "online" if profile.is_available else "offline"
    return Response({"message": f"You are now {state}.", "is_available": profile.is_available})


# ---------------------------------------------------------------------------
# 5. ARTISAN VERIFICATION
# ---------------------------------------------------------------------------

@api_view(["POST"])
def upload_certificate(request):
    """
    Certificate path: artisan uploads their trade certificate.
    Admin will review and approve/reject.
    """
    profile    = get_object_or_404(ArtisanProfile, user=request.user)
    serializer = ArtisanCertificateSerializer(data=request.data)
    if serializer.is_valid():
        serializer.save(artisan=profile)
        # Mark verification type as certificate
        profile.verification_type = "certificate"
        profile.save()
        return Response({
            "message": "Certificate uploaded. Pending admin review.",
            "certificate": serializer.data
        }, status=status.HTTP_201_CREATED)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(["POST"])
def submit_guarantor(request):
    """
    Guarantor path: artisan provides their master/boss details.
    Admin will contact the guarantor to confirm.
    """
    profile = get_object_or_404(ArtisanProfile, user=request.user)

    if hasattr(profile, "guarantor"):
        return Response(
            {"error": "Guarantor already submitted."},
            status=status.HTTP_400_BAD_REQUEST
        )
    serializer = ArtisanGuarantorSerializer(data=request.data)
    if serializer.is_valid():
        serializer.save(artisan=profile)
        profile.verification_type = "guarantor"
        profile.save()
        return Response({
            "message": "Guarantor details submitted. We will contact them to confirm.",
            "guarantor": serializer.data
        }, status=status.HTTP_201_CREATED)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


# ---------------------------------------------------------------------------
# 6. SERVICE CATEGORIES
# ---------------------------------------------------------------------------

@api_view(["GET"])
@permission_classes([permissions.AllowAny])
def list_categories(request):
    """Returns all active service categories — used in the job posting form."""
    categories = ServiceCategory.objects.filter(is_active=True)
    return Response(ServiceCategorySerializer(categories, many=True).data)


# ---------------------------------------------------------------------------
# 7. JOB REQUESTS
# ---------------------------------------------------------------------------

@api_view(["GET", "POST"])
def job_requests(request):
    """
    GET  — List open job requests (for artisans browsing available jobs).
           Shows area_label only, not the exact address.
    POST — Customer posts a new job request.
    """
    if request.method == "GET":
        jobs = JobRequest.objects.filter(status="open").order_by("-created_at")
        # For artisans: hide exact address, show area_label only
        data = JobRequestSerializer(jobs, many=True).data
        if hasattr(request.user, "artisan_profile"):
            for item in data:
                item.pop("address_text", None)
        return Response(data)

    # POST — customer creates a job request
    profile    = get_object_or_404(CustomerProfile, user=request.user)
    serializer = JobRequestSerializer(data=request.data)
    if serializer.is_valid():
        job = serializer.save(customer=profile)
        return Response({
            "message": "Job posted successfully. Waiting for quotes.",
            "job": JobRequestSerializer(job).data
        }, status=status.HTTP_201_CREATED)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(["GET"])
def my_job_requests(request):
    """Customer views their own job history."""
    profile = get_object_or_404(CustomerProfile, user=request.user)
    jobs    = JobRequest.objects.filter(customer=profile).order_by("-created_at")
    return Response(JobRequestSerializer(jobs, many=True).data)


@api_view(["GET"])
def job_request_detail(request, pk):
    job_request = get_object_or_404(JobRequest, pk=pk)
    data = JobRequestSerializer(job_request).data

    # Hide exact address from unconfirmed artisans
    if hasattr(request.user, "artisan_profile"):
        artisan_profile = request.user.artisan_profile
        if not job_request.address_visible_to_artisan(artisan_profile):
            data.pop("address_text", None)

    # Add active job status if job exists
    job = getattr(job_request, "job", None)
    if job:
        data["job_id"]     = job.id
        data["job_status"] = job.status
    else:
        data["job_id"]     = None
        data["job_status"] = job_request.status

    return Response(data)


# ---------------------------------------------------------------------------
# 8. QUOTES
# ---------------------------------------------------------------------------

@api_view(["GET", "POST"])
def quotes_for_job(request, job_pk):
    """
    GET  — Customer sees all quotes submitted for their job.
    POST — Artisan submits a structured quote for a job.
    """
    job_request = get_object_or_404(JobRequest, pk=job_pk)

    if request.method == "GET":
        quotes = Quote.objects.filter(job_request=job_request)
        return Response(QuoteSerializer(quotes, many=True).data)

    # POST — artisan submits a quote
    artisan_profile = get_object_or_404(ArtisanProfile, user=request.user)

    # Only approved artisans can quote
    if artisan_profile.verification_status != "approved":
        return Response(
            {"error": "Only verified artisans can submit quotes."},
            status=status.HTTP_403_FORBIDDEN
        )

    serializer = QuoteSerializer(data=request.data)
    if serializer.is_valid():
        quote = serializer.save(
            artisan=artisan_profile,
            job_request=job_request
        )
        return Response({
            "message": "Quote submitted successfully.",
            "quote": QuoteSerializer(quote).data
        }, status=status.HTTP_201_CREATED)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(["POST"])
def accept_quote(request, quote_pk):
    """
    Customer accepts a quote — this creates the active Job.
    All other quotes for the same job are automatically rejected.
    The artisan can now see the exact address.
    """
    quote       = get_object_or_404(Quote, pk=quote_pk)
    job_request = quote.job_request
    profile     = get_object_or_404(CustomerProfile, user=request.user)

    # Make sure the job belongs to this customer
    if job_request.customer != profile:
        return Response(
            {"error": "You can only accept quotes on your own jobs."},
            status=status.HTTP_403_FORBIDDEN
        )

    # Create the active Job
    job = Job.objects.create(
        job_request=job_request,
        accepted_quote=quote
    )

    # Mark this quote as accepted
    quote.status = "accepted"
    quote.save()

    # Reject all other quotes for this job
    Quote.objects.filter(job_request=job_request).exclude(pk=quote_pk).update(status="rejected")

    # Update job request status
    job_request.status = "confirmed"
    job_request.save()

    return Response({
        "message": "Quote accepted. Job is confirmed!",
        "job": JobSerializer(job).data
    }, status=status.HTTP_201_CREATED)


# ---------------------------------------------------------------------------
# 9. JOB STATUS UPDATES
# ---------------------------------------------------------------------------

@api_view(["POST"])
def update_job_status(request, job_pk):
    """
    Artisan updates the job status as they progress through the job.
    Valid transitions: confirmed → en_route → arrived → in_progress → pending_confirmation
    Customer then confirms → completed.
    """
    job     = get_object_or_404(Job, pk=job_pk)
    new_status = request.data.get("status")

    # Define who can set which status
    artisan_statuses  = ["en_route", "arrived", "in_progress", "pending_confirmation"]
    customer_statuses = ["completed"]

    if hasattr(request.user, "artisan_profile"):
        if new_status not in artisan_statuses:
            return Response(
                {"error": f"Artisans can only set status to: {', '.join(artisan_statuses)}"},
                status=status.HTTP_400_BAD_REQUEST
            )
        # Set timestamps
        if new_status == "in_progress" and not job.started_at:
            job.started_at = timezone.now()
        if new_status == "pending_confirmation":
            job.work_done_at = timezone.now()

    elif hasattr(request.user, "customer_profile"):
        if new_status not in customer_statuses:
            return Response(
                {"error": "Customers can only mark a job as completed."},
                status=status.HTTP_400_BAD_REQUEST
            )
        job.completed_at = timezone.now()
        # Update job request status too
        job.job_request.status = "completed"
        job.job_request.save()
        # Update artisan's completed jobs count
        artisan = job.artisan
        artisan.completed_jobs_count += 1
        artisan.save()

    job.status = new_status
    job.save()

    return Response({
        "message": f"Job status updated to '{new_status}'.",
        "job": JobSerializer(job).data
    })


@api_view(["GET"])
def job_detail(request, pk):
    """
    Full job detail — shows maps_link and exact address
    to the confirmed artisan once they're en route.
    """
    job  = get_object_or_404(Job, pk=pk)
    data = JobSerializer(job).data

    # Only show maps link once artisan is en route or beyond
    if job.status in ["confirmed", "en_route", "arrived", "in_progress", "pending_confirmation"]:
        if hasattr(request.user, "artisan_profile"):
            data["maps_link"]           = job.maps_link
            data["destination_address"] = job.destination_address
    return Response(data)


# ---------------------------------------------------------------------------
# 10. REVIEWS & PORTFOLIO
# ---------------------------------------------------------------------------

@api_view(["POST"])
def submit_review(request, job_pk):
    """
    Customer submits a rating and review after job completion.
    Also triggers creation of a PortfolioItem for the artisan.
    """
    job     = get_object_or_404(Job, pk=job_pk, status="completed")
    profile = get_object_or_404(CustomerProfile, user=request.user)

    if job.customer != profile:
        return Response(
            {"error": "You can only review your own completed jobs."},
            status=status.HTTP_403_FORBIDDEN
        )

    if hasattr(job, "review"):
        return Response(
            {"error": "You have already reviewed this job."},
            status=status.HTTP_400_BAD_REQUEST
        )

    serializer = ReviewSerializer(data=request.data)
    if serializer.is_valid():
        review = serializer.save(
            job=job,
            customer=profile,
            artisan=job.artisan
        )

        # Update the artisan's average rating
        artisan = job.artisan
        all_ratings = Review.objects.filter(artisan=artisan).values_list("rating", flat=True)
        artisan.average_rating = sum(all_ratings) / len(all_ratings)
        artisan.save()

        return Response({
            "message": "Review submitted successfully.",
            "review": ReviewSerializer(review).data
        }, status=status.HTTP_201_CREATED)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(["POST"])
def upload_after_photo(request, job_pk):
    """
    Artisan uploads the after-photo once work is done.
    Creates a PortfolioItem — not yet public until customer confirms.
    """
    job     = get_object_or_404(Job, pk=job_pk)
    artisan = get_object_or_404(ArtisanProfile, user=request.user)

    if job.artisan != artisan:
        return Response(
            {"error": "You can only upload photos for your own jobs."},
            status=status.HTTP_403_FORBIDDEN
        )

    after_photo = request.FILES.get("after_photo")
    if not after_photo:
        return Response(
            {"error": "Please upload an after photo."},
            status=status.HTTP_400_BAD_REQUEST
        )

    portfolio_item, created = PortfolioItem.objects.get_or_create(
        job=job,
        defaults={
            "artisan":  artisan,
            "category": job.job_request.category,
        }
    )
    portfolio_item.after_photo = after_photo
    portfolio_item.save()

    return Response({
        "message": "After photo uploaded. Waiting for customer confirmation.",
        "portfolio_item_id": portfolio_item.id
    })


@api_view(["POST"])
def confirm_portfolio_photo(request, job_pk):
    """
    Customer confirms the after-photo is accurate.
    This makes the portfolio item publicly visible on the artisan's profile.
    """
    job     = get_object_or_404(Job, pk=job_pk)
    profile = get_object_or_404(CustomerProfile, user=request.user)

    if job.customer != profile:
        return Response(
            {"error": "You can only confirm photos for your own jobs."},
            status=status.HTTP_403_FORBIDDEN
        )

    portfolio_item = get_object_or_404(PortfolioItem, job=job)
    portfolio_item.customer_confirmed = True
    portfolio_item.confirmed_at       = timezone.now()
    portfolio_item.save()

    return Response({
        "message": "Photo confirmed. It is now live on the artisan's portfolio."
    })

@api_view(["POST"])
def update_artisan_categories(request):
    """Artisan updates their trade categories."""
    profile = get_object_or_404(ArtisanProfile, user=request.user)
    category_ids = request.data.get("category_ids", [])

    old_cats = list(profile.categories.values_list("name", flat=True))
    profile.categories.set(category_ids)
    new_cats = list(profile.categories.values_list("name", flat=True))

    # Log the change
    ip = request.META.get("REMOTE_ADDR")
    from .models import ArtisanProfileEditHistory
    ArtisanProfileEditHistory.objects.create(
        artisan=profile,
        edited_by=request.user,
        field_name="categories",
        old_value=", ".join(old_cats),
        new_value=", ".join(new_cats),
        ip_address=ip,
    )

    return Response({"message": "Categories updated successfully."})

from django.contrib.auth.tokens import default_token_generator
from django.utils.http import urlsafe_base64_encode, urlsafe_base64_decode
from django.utils.encoding import force_bytes, force_str
from django.core.mail import send_mail
from django.conf import settings as django_settings


@api_view(["POST"])
@permission_classes([permissions.AllowAny])
def request_password_reset(request):
    """
    User submits their phone number or email.
    We send a password reset link to their email if found.
    """
    identifier = request.data.get("identifier", "").strip()
    if not identifier:
        return Response(
            {"error": "Please provide your username or phone number."},
            status=status.HTTP_400_BAD_REQUEST
        )

    # Try to find user by username or phone number
    user = None
    try:
        user = User.objects.get(username=identifier)
    except User.DoesNotExist:
        try:
            user = User.objects.get(phone_number=identifier)
        except User.DoesNotExist:
            pass

    if not user:
        # Security: don't reveal if account exists
        return Response({
            "message": "If an account with that username or phone number exists, a reset link has been sent."
        })

    # Generate token
    token = default_token_generator.make_token(user)
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    reset_link = f"{django_settings.FRONTEND_URL}/reset-password/{uid}/{token}/"

    # Send email if user has one
    if user.email:
        send_mail(
            subject="RepairArenaNG — Password Reset",
            message=f"""
Hello {user.username},

You requested a password reset for your RepairArenaNG account.

Click the link below to reset your password:
{reset_link}

This link expires in 24 hours. If you did not request this, please ignore this email.

— RepairArenaNG Team
            """,
            from_email=django_settings.DEFAULT_FROM_EMAIL,
            recipient_list=[user.email],
            fail_silently=True,
        )

    # For development: also print the link to the console
    print(f"\n🔑 PASSWORD RESET LINK for {user.username}:\n{reset_link}\n")

    return Response({
        "message": "If an account with that username or phone number exists, a reset link has been sent.",
        "dev_link": reset_link  # remove in production
    })


@api_view(["POST"])
@permission_classes([permissions.AllowAny])
def reset_password(request, uid, token):
    """
    User clicks the reset link and submits a new password.
    """
    new_password = request.data.get("new_password", "")
    confirm_password = request.data.get("confirm_password", "")

    if not new_password or not confirm_password:
        return Response(
            {"error": "Please provide and confirm your new password."},
            status=status.HTTP_400_BAD_REQUEST
        )

    if new_password != confirm_password:
        return Response(
            {"error": "Passwords do not match."},
            status=status.HTTP_400_BAD_REQUEST
        )

    if len(new_password) < 8:
        return Response(
            {"error": "Password must be at least 8 characters."},
            status=status.HTTP_400_BAD_REQUEST
        )

    try:
        user_id = force_str(urlsafe_base64_decode(uid))
        user = User.objects.get(pk=user_id)
    except (TypeError, ValueError, OverflowError, User.DoesNotExist):
        return Response(
            {"error": "Invalid reset link. Please request a new one."},
            status=status.HTTP_400_BAD_REQUEST
        )

    if not default_token_generator.check_token(user, token):
        return Response(
            {"error": "This reset link has expired or already been used. Please request a new one."},
            status=status.HTTP_400_BAD_REQUEST
        )

    user.set_password(new_password)
    user.save()

    return Response({"message": "Password reset successfully. You can now log in with your new password."})

    

    