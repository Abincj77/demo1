from django.urls import path
from .views import *
from .temporary import *


urlpatterns = [
    path('v1/job-create/', JobCreateAPIView.as_view(), name='job-create'),
    path('v1/skills/create/', SkillsAPIView.as_view(),name='skills-adding'),
    path('v1/employer-job-list', EmployerJobListView.as_view(), name='employer-job-list'),
    path('v1/job-edit/<int:pk>/', JobEditView.as_view(), name='job-edit'),

    path('v1/skills-view', SkillsListView.as_view(), name='skills-view'),
    path('v1/tags-view', TagsListView.as_view(), name='tags-view'),
    path('v1/languages-view', LanguageListView.as_view(), name='languages-view'),
    path('v1/applicant-list', ApplicantListView.as_view(), name='applicant-list'),
    path('v1/read-candidate-profile/<int:pk>', ReadCandidateProfileView.as_view(), name='read-candidate-profile'),
    path('v1/read-candidate-resume/<int:pk>', ReadCandidateResume.as_view(), name='read-candidate-resume'),
    path('v1/companydetails-save', CompanyDetailsSaveView.as_view(), name='companydetails-save'),
    path('v1/company-overview-save', CompanyOverviewSave.as_view(), name='company-overview-save'),
    path('v1/employer-company-profile-view', EmployerCompanyProfileView.as_view(), name='employer-company-profile-view'),
    path('v1/company-moreinformation-save', MoreinformationSaveView.as_view(), name='company-moreinformation-save'),
    path('v1/report-bug', ReportBugView.as_view(), name='report-bug'),
    path('v1/category-list', CategoryListAPIView.as_view(), name='category-list'),
    path('v1/employer-dashboard-view', EmployerDashboardView.as_view(), name='employer-dashboard-view'),
    path('v1/user-setting-save', UserSettingsSaveView.as_view(), name='user-setting-save'),
    path('v1/update-job-feautures/<int:pk>', JobFeaturesUpdateView.as_view(), name='update-job-feautures'),
    path('v1/notification-list', NotificationListView.as_view(), name='notification-list'),
    path('v1/notification-count/', NotificationCountView.as_view(), name='notification-count'),
    path('v1/applicant-details/', Applicantdetails.as_view(), name='applicant-details'),
    path('v1/job-dropdownlist/', JobDropdownList.as_view(), name='job-dropdownlist'),
    path('v1/all-candidate-list/', AllCandidateListView.as_view(), name='all-candidate-list'),
    path('v2/all-candidate-list/', AllCandidateListViewV2.as_view(), name='all-candidate-list'),
    path('v1/job-applicant-list/', JobApplicantsList.as_view(), name='job-applicants-list'),
    path("v1/interview-create/", InterviewScheduleCreateView.as_view(),name="interview-create"), #interviewShedule


    path('v1/job-candidate-match/<int:job_id>/', JobCandidateMatchView.as_view(), name='job-candidate-match'),
    path("v1/shortlist-or-rejected/<int:pk>/", ShortlistOrRejectedAPIView.as_view(),name="shortlist-or-rejected"),

    path("v1/interview-list/", InterviewScheduleList.as_view(),name="interview-list"),
    path("v1/employer-interview-status/<int:pk>/",EmployerInterviewStatusUpdate.as_view(),name="employer-interview-status"),
    path("v1/hired-candidate-list/", HiredCandidateList.as_view(),name="hired-candidate-list"),
    path("v1/hired-detail/", HiredDetailView.as_view(),name="hired-candidate-list"),
    path("v1/hired-job-breakdown/", JobBreakdownListView.as_view(),name="hired-job-breakdown"),
    path("v1/interview-status-list",interviewStatusList.as_view(),name="interview-status-list"), #listing for interview status
    path("v1/read-candidate-dope-result/<int:pk>",ReadCandidateDopeResult.as_view(),name="read-candidate-dope-result"),



    #-----------------------------testing space--------------------------------------------





]




