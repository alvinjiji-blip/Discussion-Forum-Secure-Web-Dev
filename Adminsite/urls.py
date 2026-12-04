
from django.urls import path
from Adminsite import views

urlpatterns = [
    path('category_page/', views.category_page, name="category_page"),
    path('save_category/', views.save_category, name="save_category"),
    path('display_category/', views.display_category, name="display_category"),
    path('display_users/', views.display_users, name="display_users"),
    path('display_request/', views.display_request, name="display_request"),

    path('admin_login_page/', views.admin_login_page, name="admin_login_page"),
    path('admin_login/', views.admin_login, name="admin_login"),
    path('admin_reg_page/', views.admin_reg_page, name="admin_reg_page"),
    path('admin_reg_save/', views.admin_reg_save, name="admin_reg_save"),

    path('edit_category/<int:c_id>/', views.edit_category, name="edit_category"),
    path('update_category/<int:c_id>/', views.update_category, name="update_category"),
    path('delete_category/<int:c_id>/', views.delete_category, name="delete_category"),
    path('delete-user/<int:user_id>/', views.delete_user, name='delete_user'),
    path('delete_req/<int:user_id>/', views.delete_req, name='delete_req'),
    path('accept_req/<int:req_id>/', views.accept_req, name='accept_req'),

    path('invitations/', views.invitations, name='invitations'),
    path('generate_invitation/', views.generate_invitation, name='generate_invitation'),
    path('revoke_invitation/<int:invitation_id>/', views.revoke_invitation, name='revoke_invitation'),

    # Super Admin - Administrator Management
    path('admin_management/', views.admin_management, name='admin_management'),
 # Super Admin - Audit Logs
    path('audit_logs/', views.audit_logs, name='audit_logs'),
    path('toggle_admin_status/<int:admin_id>/', views.toggle_admin_status, name='toggle_admin_status'),
    path('delete_admin/<int:admin_id>/', views.delete_admin, name='delete_admin'),
    path('verify-admin-otp/', views.verify_admin_otp, name='verify_admin_otp'),
]
