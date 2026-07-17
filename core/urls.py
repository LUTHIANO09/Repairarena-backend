from django.urls import path
from . import views

urlpatterns = [

    # --- AUTH ---
    path("auth/register/",    views.register,      name="register"),
    path("auth/login/",       views.login,         name="login"),
    path("auth/logout/",      views.logout,        name="logout"),

    # --- TERMS & CONDITIONS ---
    path("terms/",            views.get_active_terms, name="get-terms"),
    path("terms/agree/",      views.agree_to_terms,   name="agree-terms"),

    # --- CUSTOMER PROFILE ---
    path("profile/customer/create/", views.create_customer_profile, name="create-customer-profile"),
    path("profile/customer/",        views.customer_profile,        name="customer-profile"),

    # --- ARTISAN PROFILE ---
    path("profile/artisan/create/",  views.create_artisan_profile,  name="create-artisan-profile"),
    path("profile/artisan/",         views.artisan_profile,         name="artisan-profile"),
    path("profile/artisan/<int:pk>/",views.public_artisan_profile,  name="public-artisan-profile"),
    path("profile/artisan/availability/", views.toggle_availability, name="toggle-availability"),
    path("artisan/jobs/", views.artisan_active_jobs, name="artisan-active-jobs"),

    # --- ARTISAN VERIFICATION ---
    path("verification/certificate/", views.upload_certificate, name="upload-certificate"),
    path("verification/guarantor/",   views.submit_guarantor,   name="submit-guarantor"),

    # --- SERVICE CATEGORIES ---
    path("categories/",       views.list_categories, name="list-categories"),

    # --- JOB REQUESTS ---
    path("jobs/",             views.job_requests,      name="job-requests"),
    path("jobs/mine/",        views.my_job_requests,   name="my-job-requests"),
    path("jobs/<int:pk>/",    views.job_request_detail,name="job-request-detail"),

    # --- QUOTES ---
    path("jobs/<int:job_pk>/quotes/",        views.quotes_for_job, name="quotes-for-job"),
    path("quotes/<int:quote_pk>/accept/",    views.accept_quote,   name="accept-quote"),

    # --- JOB STATUS & DETAIL ---
    path("active-jobs/<int:pk>/",            views.job_detail,         name="job-detail"),
    path("active-jobs/<int:job_pk>/status/", views.update_job_status,  name="update-job-status"),

    # --- REVIEWS & PORTFOLIO ---
    path("active-jobs/<int:job_pk>/review/",          views.submit_review,          name="submit-review"),
    path("active-jobs/<int:job_pk>/after-photo/",     views.upload_after_photo,     name="upload-after-photo"),
    path("active-jobs/<int:job_pk>/confirm-photo/",   views.confirm_portfolio_photo,name="confirm-portfolio-photo"),

    #-- update categories 
    path("profile/artisan/categories/", views.update_artisan_categories, name="update-artisan-categories"),

    path("auth/request-password-reset/", views.request_password_reset, name="request-password-reset"),
    path("auth/reset-password/<str:uid>/<str:token>/", views.reset_password, name="reset-password"),
    
]