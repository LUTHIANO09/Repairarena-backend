from django.conf import settings
from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator
from django.contrib.auth.models import AbstractUser


# ---------------------------------------------------------------------------
# 1. USER
# ---------------------------------------------------------------------------

class User(AbstractUser):
    """
    Our custom User model. We extend Django's built-in AbstractUser so we
    keep all the default auth features (password hashing, login, etc.)
    but add our own fields on top.
    Phone number is the primary login credential (OTP-based).
    """
    class UserType(models.TextChoices):
        CUSTOMER = "customer", "Customer"
        ARTISAN  = "artisan",  "Artisan"
        ADMIN    = "admin",    "Admin"

    phone_number     = models.CharField(max_length=15, unique=True)
    user_type        = models.CharField(max_length=10, choices=UserType.choices)
    is_phone_verified = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.username} ({self.user_type})"


# ---------------------------------------------------------------------------
# 2. SERVICE CATEGORIES
# ---------------------------------------------------------------------------

class ServiceCategory(models.Model):
    """
    The types of services available on the platform.
    e.g. Plumber, Electrician, AC Technician, Carpenter
    """
    name      = models.CharField(max_length=100, unique=True)
    icon      = models.ImageField(upload_to="categories/icons/", blank=True, null=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        verbose_name_plural = "Service Categories"

    def __str__(self):
        return self.name


# ---------------------------------------------------------------------------
# 3. CUSTOMER PROFILE
# ---------------------------------------------------------------------------

class CustomerProfile(models.Model):
    """
    Extra info for users who are customers.
    Linked one-to-one to the User model.
    default_address is captured at registration and used only as a
    pre-fill suggestion when the customer posts a new job request.
    """
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="customer_profile"
    )
    # Captured at registration — used as a convenience pre-fill per job,
    # but the customer must always confirm/change location when posting a job.
    default_address = models.CharField(max_length=255)
    latitude        = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude       = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    profile_photo   = models.ImageField(upload_to="customers/photos/", blank=True, null=True)

    def __str__(self):
        return f"Customer: {self.user.username}"


# ---------------------------------------------------------------------------
# 4. ARTISAN PROFILE
# ---------------------------------------------------------------------------

class ArtisanProfile(models.Model):
    """
    Extra info for users who are artisans.
    Includes verification status, location, ratings, and bank details for payouts.
    """
    class VerificationStatus(models.TextChoices):
        PENDING  = "pending",  "Pending"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"

    class VerificationType(models.TextChoices):
        CERTIFICATE = "certificate", "Certificate"
        GUARANTOR   = "guarantor",   "Guarantor"
        NONE        = "none",        "Not submitted yet"

    user       = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="artisan_profile"
    )
    categories          = models.ManyToManyField(ServiceCategory, related_name="artisans")
    bio                 = models.TextField(blank=True)
    years_of_experience = models.PositiveIntegerField(default=0)

    # Location — used to match artisans to nearby job requests
    latitude  = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)

    # Verification
    verification_status = models.CharField(
        max_length=10, choices=VerificationStatus.choices, default=VerificationStatus.PENDING
    )
    verification_type = models.CharField(
        max_length=15, choices=VerificationType.choices, default=VerificationType.NONE
    )

    # Ratings — updated each time a new review is submitted
    average_rating      = models.DecimalField(max_digits=3, decimal_places=2, default=0)
    completed_jobs_count = models.PositiveIntegerField(default=0)

    # Availability toggle (like an Uber driver going online/offline)
    is_available = models.BooleanField(default=True)

    # Bank details — needed for Paystack payouts after job completion
    bank_name             = models.CharField(max_length=100, blank=True)
    bank_account_number   = models.CharField(max_length=20, blank=True)
    bank_code             = models.CharField(max_length=10, blank=True)
    paystack_recipient_code = models.CharField(max_length=100, blank=True)

    # Phase 2: priority listing subscription
    subscription_tier = models.CharField(
        max_length=20,
        choices=[("free", "Free"), ("priority", "Priority Listing")],
        default="free"
    )

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Artisan: {self.user.username} ({self.verification_status})"


# ---------------------------------------------------------------------------
# 5. ARTISAN VERIFICATION DOCUMENTS
# ---------------------------------------------------------------------------

class ArtisanCertificate(models.Model):
    """
    Certificate path: artisan uploads a formal certificate from a
    trade school, NABTEB, or apprenticeship completion document.
    """
    artisan             = models.ForeignKey(ArtisanProfile, on_delete=models.CASCADE, related_name="certificates")
    certificate_file    = models.FileField(upload_to="artisans/certificates/")
    issuing_institution = models.CharField(max_length=150)
    date_issued         = models.DateField(null=True, blank=True)
    uploaded_at         = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Certificate — {self.artisan.user.username} / {self.issuing_institution}"


class ArtisanGuarantor(models.Model):
    """
    Guarantor path: for artisans without a formal certificate,
    they provide the name and phone of the master/boss who trained them.
    We contact the guarantor to confirm before approving the artisan.
    """
    artisan                  = models.OneToOneField(ArtisanProfile, on_delete=models.CASCADE, related_name="guarantor")
    guarantor_name           = models.CharField(max_length=150)
    guarantor_phone          = models.CharField(max_length=15)
    guarantor_relationship   = models.CharField(max_length=50, blank=True)
    is_confirmed             = models.BooleanField(default=False)
    confirmed_at             = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"Guarantor for {self.artisan.user.username}: {self.guarantor_name}"


# ---------------------------------------------------------------------------
# 6. TERMS & CONDITIONS
# ---------------------------------------------------------------------------

class TermsAndConditions(models.Model):
    """
    Stores each version of the Terms & Conditions.
    When terms are updated, a new version is created and users
    are prompted to re-accept before continuing.
    """
    version        = models.CharField(max_length=10)   # e.g. "1.0", "1.1"
    content        = models.TextField()
    user_type      = models.CharField(
        max_length=10,
        choices=[("customer", "Customer"), ("artisan", "Artisan"), ("both", "Both")]
    )
    effective_date = models.DateField()
    is_active      = models.BooleanField(default=True)

    def __str__(self):
        return f"Terms v{self.version} ({self.user_type})"


class UserAgreement(models.Model):
    """
    Records exactly when a user agreed to which version of the terms.
    This is our audit trail — legally important.
    """
    user       = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="agreements"
    )
    terms      = models.ForeignKey(TermsAndConditions, on_delete=models.CASCADE)
    agreed_at  = models.DateTimeField(auto_now_add=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)

    def __str__(self):
        return f"{self.user.username} agreed to Terms v{self.terms.version}"


# ---------------------------------------------------------------------------
# 7. JOB REQUEST (customer posts a job — the "ride request" equivalent)
# ---------------------------------------------------------------------------

class JobRequest(models.Model):
    """
    A customer's request for a service.
    Artisans see this and send quotes in response (inDrive-style bidding).
    """
    class Status(models.TextChoices):
        OPEN      = "open",      "Open"
        QUOTED    = "quoted",    "Quoted"
        CONFIRMED = "confirmed", "Confirmed"
        IN_PROGRESS = "in_progress", "In Progress"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"
        DISPUTED  = "disputed",  "Disputed"

    customer    = models.ForeignKey(CustomerProfile, on_delete=models.CASCADE, related_name="job_requests")
    category    = models.ForeignKey(ServiceCategory, on_delete=models.SET_NULL, null=True)
    description = models.TextField()

    # Location explicitly confirmed by the customer at job-posting time.
    # Pre-filled from CustomerProfile.default_address but always editable.
    address_text = models.CharField(max_length=255)
    # Shown to artisans BEFORE they're confirmed — general area only, not exact address.
    area_label   = models.CharField(max_length=100, blank=True)
    latitude     = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude    = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)

    budget_min  = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    budget_max  = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)

    # Optional: what the customer wants the finished result to look like
    reference_photo = models.ImageField(upload_to="jobs/reference_photos/", blank=True, null=True)
    reference_note  = models.CharField(max_length=255, blank=True)

    status     = models.CharField(max_length=15, choices=Status.choices, default=Status.OPEN)
    created_at = models.DateTimeField(auto_now_add=True)

    def address_visible_to_artisan(self, artisan_profile):
        """
        Only returns True once this artisan's quote has been accepted
        and a Job created. Until then, show only area_label.
        """
        job = getattr(self, "job", None)
        return bool(job and job.accepted_quote.artisan_id == artisan_profile.id)

    @property
    def maps_link(self):
        """Ready-made Google Maps link using the job's coordinates."""
        return f"https://www.google.com/maps/search/?api=1&query={self.latitude},{self.longitude}"

    def __str__(self):
        return f"JobRequest #{self.pk} — {self.category} ({self.status})"


class JobRequestPhoto(models.Model):
    """Photos of the current problem (e.g. broken pipe, damaged wall)."""
    job_request = models.ForeignKey(JobRequest, on_delete=models.CASCADE, related_name="current_state_photos")
    photo       = models.ImageField(upload_to="jobs/current_state_photos/")
    uploaded_at = models.DateTimeField(auto_now_add=True)


# ---------------------------------------------------------------------------
# 8. QUOTE (artisan's bid on a job request)
# ---------------------------------------------------------------------------

class Quote(models.Model):
    """
    Structured quotation submitted by an artisan on an open JobRequest.
    Every artisan uses the same template — ensures consistency and makes
    it easy for customers to compare quotes side by side.
    """
    class Status(models.TextChoices):
        PENDING  = "pending",  "Pending"
        ACCEPTED = "accepted", "Accepted"
        REJECTED = "rejected", "Rejected"

    class Availability(models.TextChoices):
        TODAY    = "today",    "Today"
        TOMORROW = "tomorrow", "Tomorrow"
        CUSTOM   = "custom",   "Custom Date"

    # Core relationship fields
    job_request = models.ForeignKey(
        JobRequest, on_delete=models.CASCADE, related_name="quotes"
    )
    artisan = models.ForeignKey(
        ArtisanProfile, on_delete=models.CASCADE, related_name="quotes"
    )

    # --- SECTION 1: Scope ---
    scope_of_work = models.TextField(
        help_text="Describe exactly what you will do for this job."
    )
    materials_needed = models.TextField(
        blank=True,
        help_text="List the materials you will bring to the job."
    )

    # --- SECTION 2: Pricing ---
    labour_cost     = models.DecimalField(max_digits=10, decimal_places=2)
    materials_cost  = models.DecimalField(
        max_digits=10, decimal_places=2, default=0,
        help_text="Cost of materials if the customer is paying for them."
    )
    # Total is stored separately so artisan can adjust if needed
    # (e.g. they might offer a discount on the sum)
    quoted_price = models.DecimalField(
        max_digits=10, decimal_places=2,
        help_text="Total price the customer will pay."
    )

    # --- SECTION 3: Timeline ---
    estimated_duration_hours = models.PositiveIntegerField(
        null=True, blank=True,
        help_text="How many hours will this job take?"
    )
    estimated_duration_days = models.PositiveIntegerField(
        null=True, blank=True,
        help_text="For bigger jobs — how many days?"
    )
    availability = models.CharField(
        max_length=10, choices=Availability.choices, default=Availability.TODAY,
        help_text="When can you start this job?"
    )
    custom_start_date = models.DateField(
        null=True, blank=True,
        help_text="If availability is 'Custom', specify the date."
    )

    # --- SECTION 4: Guarantee ---
    has_warranty    = models.BooleanField(
        default=False,
        help_text="Do you guarantee your work?"
    )
    warranty_days   = models.PositiveIntegerField(
        null=True, blank=True,
        help_text="How many days is your work guaranteed for?"
    )

    # --- SECTION 5: Additional notes ---
    additional_notes = models.TextField(
        blank=True,
        help_text="Any other information the customer should know."
    )

    # --- STATUS & TIMESTAMPS ---
    status     = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("job_request", "artisan")

    def __str__(self):
        return f"Quote by {self.artisan.user.username} — ₦{self.quoted_price}"

# ---------------------------------------------------------------------------
# 9. JOB (created once a quote is accepted — the active booking)
# ---------------------------------------------------------------------------

class Job(models.Model):
    class Status(models.TextChoices):
        CONFIRMED            = "confirmed",            "Confirmed"
        ARTISAN_EN_ROUTE     = "en_route",             "Artisan En Route"
        ARRIVED              = "arrived",              "Arrived"
        IN_PROGRESS          = "in_progress",          "In Progress"
        PENDING_CONFIRMATION = "pending_confirmation", "Work Done — Pending Customer Confirmation"
        COMPLETED            = "completed",            "Completed"
        CANCELLED            = "cancelled",            "Cancelled"

    job_request    = models.OneToOneField(JobRequest, on_delete=models.CASCADE, related_name="job")
    accepted_quote = models.OneToOneField(Quote, on_delete=models.CASCADE, related_name="job")
    status         = models.CharField(max_length=25, choices=Status.choices, default=Status.CONFIRMED)
    started_at     = models.DateTimeField(null=True, blank=True)
    work_done_at   = models.DateTimeField(null=True, blank=True)
    completed_at   = models.DateTimeField(null=True, blank=True)

    @property
    def customer(self):
        return self.job_request.customer

    @property
    def artisan(self):
        return self.accepted_quote.artisan

    @property
    def destination_address(self):
        """Exact address — only shown to the confirmed artisan via this Job object."""
        return self.job_request.address_text

    @property
    def maps_link(self):
        """One-tap Get Directions — shown once status moves to en_route."""
        return self.job_request.maps_link

    def __str__(self):
        return f"Job #{self.pk} — {self.status}"


# ---------------------------------------------------------------------------
# 10. PAYMENT
# ---------------------------------------------------------------------------

class Payment(models.Model):
    class Method(models.TextChoices):
        CARD          = "card",          "Card"
        BANK_TRANSFER = "bank_transfer", "Bank Transfer"
        USSD          = "ussd",          "USSD"

    class Status(models.TextChoices):
        PENDING  = "pending",  "Pending"
        HELD     = "held",     "Held (Escrow)"
        RELEASED = "released", "Released to Artisan"
        REFUNDED = "refunded", "Refunded to Customer"

    job                     = models.OneToOneField(Job, on_delete=models.CASCADE, related_name="payment")
    amount                  = models.DecimalField(max_digits=10, decimal_places=2)
    commission_rate_percent = models.DecimalField(max_digits=5, decimal_places=2)
    commission_amount       = models.DecimalField(max_digits=10, decimal_places=2)
    artisan_payout_amount   = models.DecimalField(max_digits=10, decimal_places=2)
    payment_method          = models.CharField(max_length=15, choices=Method.choices)
    paystack_reference      = models.CharField(max_length=100, unique=True)
    paystack_transfer_code  = models.CharField(max_length=100, blank=True)
    status                  = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    paid_at                 = models.DateTimeField(null=True, blank=True)
    released_at             = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"Payment for Job #{self.job_id} — {self.status}"


# ---------------------------------------------------------------------------
# 11. REVIEWS
# ---------------------------------------------------------------------------

class Review(models.Model):
    job        = models.OneToOneField(Job, on_delete=models.CASCADE, related_name="review")
    customer   = models.ForeignKey(CustomerProfile, on_delete=models.CASCADE, related_name="reviews_given")
    artisan    = models.ForeignKey(ArtisanProfile, on_delete=models.CASCADE, related_name="reviews_received")
    rating     = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    comment    = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.rating}★ for {self.artisan.user.username}"


# ---------------------------------------------------------------------------
# 12. PORTFOLIO
# ---------------------------------------------------------------------------

class PortfolioItem(models.Model):
    artisan            = models.ForeignKey(ArtisanProfile, on_delete=models.CASCADE, related_name="portfolio_items")
    job                = models.OneToOneField(Job, on_delete=models.CASCADE, related_name="portfolio_item")
    category           = models.ForeignKey(ServiceCategory, on_delete=models.SET_NULL, null=True)
    after_photo        = models.ImageField(upload_to="portfolio/after_photos/")
    customer_confirmed = models.BooleanField(default=False)
    confirmed_at       = models.DateTimeField(null=True, blank=True)
    is_featured        = models.BooleanField(default=False)
    created_at         = models.DateTimeField(auto_now_add=True)

    @property
    def before_photos(self):
        return self.job.job_request.current_state_photos.all()

    @property
    def linked_review(self):
        return getattr(self.job, "review", None)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Portfolio — {self.artisan.user.username} (Job #{self.job_id})"


# ---------------------------------------------------------------------------
# 13. DISPUTES
# ---------------------------------------------------------------------------

class Dispute(models.Model):
    class Status(models.TextChoices):
        OPEN     = "open",     "Open"
        RESOLVED = "resolved", "Resolved"
        REFUNDED = "refunded", "Refunded"

    job              = models.ForeignKey(Job, on_delete=models.CASCADE, related_name="disputes")
    raised_by        = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    reason           = models.TextField()
    status           = models.CharField(max_length=10, choices=Status.choices, default=Status.OPEN)
    resolution_notes = models.TextField(blank=True)
    created_at       = models.DateTimeField(auto_now_add=True)
    resolved_at      = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"Dispute on Job #{self.job_id} ({self.status})"


# ---------------------------------------------------------------------------
# 14. ARTISAN PROFILE EDIT HISTORY
# ---------------------------------------------------------------------------

class ArtisanProfileEditHistory(models.Model):
    """
    Records every time an Artisan edits their profile.
    Admin can see the full history of changes per Artisan.
    """
    artisan      = models.ForeignKey(
        ArtisanProfile, on_delete=models.CASCADE,
        related_name="edit_history"
    )
    edited_at    = models.DateTimeField(auto_now_add=True)
    edited_by    = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, related_name="profile_edits"
    )
    # Snapshot of what changed
    field_name   = models.CharField(max_length=100)
    old_value    = models.TextField(blank=True, null=True)
    new_value    = models.TextField(blank=True, null=True)
    ip_address   = models.GenericIPAddressField(null=True, blank=True)

    class Meta:
        ordering = ["-edited_at"]
        verbose_name = "Profile Edit"
        verbose_name_plural = "Profile Edit History"

    def __str__(self):
        return f"{self.artisan.user.username} changed {self.field_name} at {self.edited_at:%Y-%m-%d %H:%M}"