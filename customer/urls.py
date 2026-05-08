from django.urls import path
from .views import *
from .temporary import *

from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

urlpatterns = [
    path('', Welcome.as_view(), name='welcome'),
    path('v1/token/', TokenObtainPairView.as_view(), name='token_obtain_pair'),
    # path('v1/token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    path("v1/token/refresh/", CustomTokenRefreshView.as_view(), name="token_refresh"),
    path('v1/register/', RegisterAPI.as_view(), name="register"), # Register new user
    path('v1/login/', LoginAPI.as_view(), name="login"), # Login user
    path('v1/login-with-password/',LoginWithPassword.as_view(), name='login-with-password'),
    path('v1/resend-otp/', ResendOTPView.as_view(), name="resend-otp"),
    path('v1/verify-otp/', VerifyOTPView.as_view(), name="verify-otp"), # Login user
    path('v1/logout/', LogoutView.as_view(), name="logout"), # Logout user

    path('v1/job-list/', JobListView.as_view(), name="job-list"),
    path('v1/personalized-jobs-list/', PersonalizedJobsListView.as_view(), name="personalized-jobs-list"),
    path('v1/similar-jobs-list/', SimilarJobListView.as_view(), name="similar-jobs-list"),
    path('v1/save-job/', SaveJobView.as_view(), name="save-job"),
    path('v1/saved-job-list/', SaveJobListView.as_view(), name="saved-job-list"),
    path('v1/apply-job/', ApplyJobView.as_view(), name="apply-job"),
    path('v1/applied-job-list/', AppliedJobsListView.as_view(), name="applied-job-list"),
    path('v1/cancel-job-application/', CancelJobApplicationView.as_view(), name="cancel-job-application"),
    
    path('v1/request-password-reset/', PasswordResetRequestView.as_view(), name="request-password-reset"),
    path('v1/confirm-password-reset/<str:token>/', PasswordResetConfirmView.as_view(), name="confirm-password-reset"),
    path('v1/change-password/', ChangePasswordView.as_view(), name="change-password"),

    #User profile details
    path('v1/personal-details', PersonalDetailCreateView.as_view(), name="personal-details"),
    path('v1/add-and-verify', AddAndVerifyView.as_view(), name="add-and-verify"),
    path('v1/profile-verify', ProfileVerificationView.as_view(), name="profile-verify"),
    path('v1/location-save', LocationSaveView.as_view(), name="location-save"),
    path('v1/moreinformation-save', MoreInformationSaveView.as_view(), name="moreinformation-save"),
    path('v1/skills-save', SkillsSaveView.as_view(), name="skills-save"),
    path('v1/resume-upload', ResumeUploadView.as_view(), name="resume-upload"),
    path('v1/summary-save', SummarySaveView.as_view(), name="summary-save"),
    path('v1/coverletter-save', CoverLetterSaveView.as_view(), name="coverletter-save"),
    path('v1/education-save', EducationSaveView.as_view(), name="education-save"),
    path('v1/experience-save', AddWorkExperienceView.as_view(), name="experience-save"),
    path('v1/experience-file-upload', ExperienceFileUploadView.as_view(), name="experience-file-upload"),
    path('v1/experience-delete/<int:pk>', DeleteWorkExperienceView.as_view(), name="experience-delete"),
    path('v1/education-delete/<int:pk>', DeleteEducationView.as_view(), name="education-delete"),
    path('v1/userprofile-view', UserProfileView.as_view(), name="userprofile-view"),
    path('v1/academic-project-save', AcademicProjectsSaveView.as_view(), name="academic-project-save"),
    path('v1/academic-project-delete/<int:pk>', AcademicProjectDeleteView.as_view(), name="academic-project-delete"),
    
    path('v1/looking-for-newrole', LookingForNewRoleView.as_view(), name="looking-for-newrole"),
    path('v1/profile-pic-upload', UserProfileUploadView.as_view(), name="profile-pic-upload"),
    path('v1/resume-view', ResumeView.as_view(), name="resume-view"),
    
    path('v1/company-list', CompanyListView.as_view(), name="company-list"),
    path('v1/job-details/<int:pk>/', JobDetailView.as_view(), name="job-details"),
    path('v1/company-profile-view/<int:pk>/', CompanyProfileView.as_view(), name="company-profile-view"),
    path('v1/company-job-list', CompanyJobListView.as_view(), name="company-job-list"),
    path('v1/job-application-summary/<int:id>/', JobApplicationSummaryView.as_view(), name="job-application-summary"),
    path('v1/changed-time-ago', PasswordChagedTimeView.as_view(), name="changed-time-ago"),
    path('v1/delete-user-account', DeleteUserAccount.as_view(), name="delete-user-account"),
    path('v1/open-to-update', OpentoUpdateView.as_view(), name="open-to-update"),

    path('v1/Resend-otp/',ResendOTPView.as_view(), name='Resend-otp'),

    path('v1/fubia/auth/', FubiaAuthView.as_view(), name='fubia-auth'),
    path("v1/dope-profile-update/", DopeProfileUpdate.as_view(),name="dope-profile-update"),
    path("v1/candidate-interview-status/<int:pk>/",CandidateInterviewStatusUpdateview.as_view(),name="candidate-interview-status"),
    path("v1/candidate-interview-list/<int:pk>/", CandidateInterviewScheduleListView.as_view(),name="candidate-interview-list"),



    
    #-----------------------------testing space--------------------------------------------

    # path('v2/test/register/', RegisterAPITest.as_view(), name="register"), # Register new user
    # path('v2/Resend-otp/',ResendOTPViewTest.as_view(), name='Resend-otp'),
  

    path("v2/badge-create/", BadgeCreateView.as_view(),name="badge-create/"),
    path("v2/badge-list/", BadgeListView.as_view(),name="badge-list"),
    path("v2/badge-details/<int:pk>/", BadgeDetailView.as_view(),name="badge-details"),
    path("v2/badge-update/<int:pk>/", BadgeUpdateView.as_view(),name="badge-update"),

    path("v2/streak-create/", StreakCreateView.as_view(),name="streak-create/"),
    path("v2/streak-list/", StreakListView.as_view(),name="streak-list"),
    path("v2/streak-details/<int:pk>/", StreakDetailView.as_view(),name="streak-details"),
    path("v2/streak-update/<int:pk>/", StreakUpdateView.as_view(),name="streak-update"),

    
    
]