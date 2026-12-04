from django.db.models.deletion import ProtectedError
import secrets
import hashlib

from functools import wraps
from datetime import timedelta
from django.core.mail import send_mail
from django.conf import settings
from django.shortcuts import render, redirect, get_object_or_404
from django.utils.datastructures import MultiValueDictKeyError
from django.core.files.storage import FileSystemStorage
from django.contrib import messages
from django.contrib.auth.hashers import check_password
from django.utils import timezone

from Website.models import CategoryDB, RegisterDB, CategoryRequest
from .models import Admin_RegDB, AdminInvitation, AdminAuditLog


# -----------------------------------------
# ADMIN ACCESS CONTROL
# -----------------------------------------

def admin_required(view_func):
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):

        admin_id = request.session.get('admin_id')

        if not admin_id:
            messages.error(request, "Please log in to continue.")
            return redirect('admin_login_page')

        admin = Admin_RegDB.objects.filter(
            id=admin_id,
            is_active=True
        ).first()

        if not admin:
            request.session.flush()
            messages.error(request, "Your administrator account is inactive.")
            return redirect('admin_login_page')

        request.admin_user = admin
        return view_func(request, *args, **kwargs)

    return wrapper


def super_admin_required(view_func):
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):

        admin_id = request.session.get('admin_id')

        if not admin_id:
            messages.error(request, "Please log in to continue.")
            return redirect('admin_login_page')

        admin = Admin_RegDB.objects.filter(
            id=admin_id,
            is_active=True
        ).first()

        if not admin:
            request.session.flush()
            messages.error(request, "Your administrator account is inactive.")
            return redirect('admin_login_page')

        if admin.role != 'SUPER_ADMIN':
            messages.error(
                request,
                "You do not have permission to access this page."
            )
            return redirect('category_page')

        request.admin_user = admin
        return view_func(request, *args, **kwargs)

    return wrapper


# -----------------------------------------
# CATEGORY MANAGEMENT
# -----------------------------------------

@admin_required
def category_page(request):
    return render(request, "Add_Category.html")



@admin_required
def save_category(request):
    if request.method == "POST":

        c_name = request.POST.get('cat_name', '').strip()
        c_img = request.FILES.get('cat_image')

        if not c_name:
            messages.error(request, "Please enter a category name.")
            return redirect(category_page)

        if CategoryDB.objects.filter(Cat_Name__iexact=c_name).exists():
            messages.warning(
                request,
                "Category already exists! Please choose a different name."
            )
            return redirect(category_page)

        if not c_img:
            messages.error(request, "Please select a category image.")
            return redirect(category_page)

        CategoryDB.objects.create(
            Cat_Name=c_name,
            Cat_Image=c_img
        )

        AdminAuditLog.objects.create(
            admin=request.admin_user,
            action='CREATE_CATEGORY',
            description=f"Created category: {c_name}"
        )

        messages.success(request, "Category added successfully!")
        return redirect(category_page)

    return redirect(category_page)


@admin_required
def edit_category(request, c_id):
    data = get_object_or_404(CategoryDB, id=c_id)
    return render(request, "Edit_Category.html", {'data': data})


@admin_required
def display_category(request):
    data = CategoryDB.objects.all()
    return render(request, "Display_Category.html", {'data': data})


@admin_required
def display_users(request):
    users = RegisterDB.objects.all()
    return render(request, "Display_User.html", {'users': users})


@admin_required
def display_request(request):
    req = CategoryRequest.objects.all().order_by('-created_at')
    return render(request, "Category_Requests.html", {'req': req})



@admin_required
def accept_req(request, req_id):

    if request.method != "POST":
        return redirect('display_request')

    category_request = get_object_or_404(CategoryRequest, id=req_id)

    if CategoryDB.objects.filter(
        Cat_Name__iexact=category_request.name
    ).exists():
        messages.warning(request, "This category already exists.")
        return redirect('display_request')

    category_name = category_request.name
    requester = category_request.user.username

    CategoryDB.objects.create(
        Cat_Name=category_name,
        Cat_Image=category_request.image.name
    )

    category_request.delete()

    AdminAuditLog.objects.create(
        admin=request.admin_user,
        action='ACCEPT_REQUEST',
        description=(
            f"Accepted category request: {category_name} "
            f"(requested by {requester})"
        )
    )

    messages.success(
        request,
        "Category accepted and added successfully!"
    )

    return redirect('display_request')



@admin_required
def update_category(request, c_id):

    if request.method != "POST":
        return redirect('display_category')

    category = get_object_or_404(CategoryDB, id=c_id)

    cn = request.POST.get('cat_name', '').strip()
    ima = request.FILES.get('cat_image')

    if not cn:
        messages.error(request, "Category name cannot be empty.")
        return redirect('display_category')

    if CategoryDB.objects.filter(
        Cat_Name__iexact=cn
    ).exclude(id=c_id).exists():

        messages.warning(
            request,
            "Another category with this name already exists."
        )
        return redirect('display_category')

    category.Cat_Name = cn

    if ima:
        category.Cat_Image = ima

    category.save()

    AdminAuditLog.objects.create(
        admin=request.admin_user,
        action='UPDATE_CATEGORY',
        description=f"Updated category: {cn}"
    )

    messages.success(request, "Category updated successfully!")

    return redirect('display_category')



@admin_required
def delete_category(request, c_id):

    if request.method != "POST":
        return redirect('display_category')
    category = get_object_or_404(CategoryDB, id=c_id)
    category_name = category.Cat_Name

    category.delete()

    AdminAuditLog.objects.create(
        admin=request.admin_user,
        action='DELETE_CATEGORY',
        description=f"Deleted category: {category_name}"
    )

    messages.success(request, "Category deleted successfully.")
    return redirect(display_category)

@admin_required
def delete_user(request, user_id):

    if request.method != "POST":
        return redirect('display_users')

    user = get_object_or_404(RegisterDB, id=user_id)
    username = user.username

    user.delete()

    AdminAuditLog.objects.create(
        admin=request.admin_user,
        action='DELETE_USER',
        description=f"Deleted user: {username}"
    )

    messages.success(request, "User deleted successfully.")
    return redirect('display_users')





@admin_required
def delete_req(request, req_id):

    if request.method != "POST":
        return redirect('display_request')

    category_request = get_object_or_404(CategoryRequest, id=req_id)

    category_name = category_request.name
    requester = category_request.user.username

    category_request.delete()

    AdminAuditLog.objects.create(
        admin=request.admin_user,
        action='DELETE_REQUEST',
        description=(
            f"Deleted category request: {category_name} "
            f"(requested by {requester})"
        )
    )

    messages.success(request, "Category request deleted successfully!")

    return redirect('display_request')




# -----------------------------------------
# ADMIN LOGIN
# -----------------------------------------

def admin_login_page(request):
    return render(request, "Admin_Login.html")



def admin_login(request):
    if request.method != "POST":
        return redirect('admin_login_page')

    l_name = request.POST.get('lo_mail', '').strip()
    l_pwd = request.POST.get('lo_pass', '')

    user = Admin_RegDB.objects.filter(
        email=l_name,
        is_active=True
    ).first()

    if not user:
        messages.error(request, "Invalid email or password.")
        return redirect('admin_login_page')

    # Check whether the account is temporarily locked
    if user.locked_until and timezone.now() < user.locked_until:
        remaining_minutes = max(
            1,
            int(
                (user.locked_until - timezone.now()).total_seconds()
                // 60
            ) + 1
        )

        messages.error(
            request,
            f"Account temporarily locked. Try again in approximately "
            f"{remaining_minutes} minutes."
        )
        return redirect('admin_login_page')

    # Clear an expired lockout
    if user.locked_until and timezone.now() >= user.locked_until:
        user.failed_login_attempts = 0
        user.locked_until = None
        user.save(update_fields=[
            'failed_login_attempts',
            'locked_until'
        ])

    # Verify the administrator's password
    password_valid = check_password(l_pwd, user.password)

    # Handle an incorrect password
    if not password_valid:
        user.failed_login_attempts += 1

        if user.failed_login_attempts >= 5:
            user.locked_until = timezone.now() + timedelta(minutes=15)

            user.save(update_fields=[
                'failed_login_attempts',
                'locked_until'
            ])

            messages.error(
                request,
                "Too many incorrect attempts. Your account is locked "
                "for 15 minutes."
            )
        else:
            user.save(update_fields=['failed_login_attempts'])

            remaining_attempts = 5 - user.failed_login_attempts

            messages.error(
                request,
                f"Invalid email or password. "
                f"{remaining_attempts} attempts remaining."
            )

        return redirect('admin_login_page')

    # Reset failed attempts after a correct password
    user.failed_login_attempts = 0
    user.locked_until = None
    user.save(update_fields=[
        'failed_login_attempts',
        'locked_until'
    ])

    if not user.email:
        messages.error(
            request,
            "Your administrator account has no email address."
        )
        return redirect('admin_login_page')

    # Generate a six-digit OTP
    otp = str(secrets.randbelow(900000) + 100000)

    # Store only the hashed OTP in the session
    request.session.cycle_key()
    request.session['pending_admin_otp'] = {
        'admin_id': user.id,
        'otp_hash': hashlib.sha256(otp.encode()).hexdigest(),
        'expires_at': (
            timezone.now() +
            timedelta(minutes=settings.OTP_EXPIRY_MINUTES)
        ).timestamp(),
        'attempts': 0
    }

    # Send OTP to the administrator's registered email
    try:
        send_mail(
            'Discussion Forum - Admin Login Verification',
            f'Your administrator login code is {otp}. '
            f'It expires in {settings.OTP_EXPIRY_MINUTES} minutes.',
            settings.DEFAULT_FROM_EMAIL,
            [user.email],
            fail_silently=False
        )
    except Exception:
        request.session.pop('pending_admin_otp', None)

        messages.error(
            request,
            "Unable to send the verification code. Please try again."
        )
        return redirect('admin_login_page')

    messages.success(
        request,
        "A verification code has been sent to your registered email."
    )

    return redirect('verify_admin_otp')
# -----------------------------------------
# ADMIN REGISTRATION
# INVITATION-ONLY REGISTRATION
# -----------------------------------------


def verify_admin_otp(request):
    pending = request.session.get('pending_admin_otp')

    if not pending:
        messages.error(request, "Please log in first.")
        return redirect('admin_login_page')

    if request.method == "POST":
        otp_entered = request.POST.get('otp', '').strip()

        if timezone.now().timestamp() > pending['expires_at']:
            request.session.pop('pending_admin_otp', None)
            messages.error(
                request,
                "The verification code has expired. Please log in again."
            )
            return redirect('admin_login_page')

        if pending['attempts'] >= 5:
            request.session.pop('pending_admin_otp', None)
            messages.error(
                request,
                "Too many incorrect attempts. Please log in again."
            )
            return redirect('admin_login_page')

        if not otp_entered.isdigit() or len(otp_entered) != 6:
            pending['attempts'] += 1
            request.session['pending_admin_otp'] = pending
            messages.error(request, "Enter a valid six-digit code.")
            return redirect('verify_admin_otp')

        entered_hash = hashlib.sha256(otp_entered.encode()).hexdigest()

        if not secrets.compare_digest(
            entered_hash,
            pending['otp_hash']
        ):
            pending['attempts'] += 1
            request.session['pending_admin_otp'] = pending

            if pending['attempts'] >= 5:
                request.session.pop('pending_admin_otp', None)
                messages.error(
                    request,
                    "Too many incorrect attempts. Please log in again."
                )
                return redirect('admin_login_page')

            messages.error(request, "Incorrect verification code.")
            return redirect('verify_admin_otp')

        admin = Admin_RegDB.objects.filter(
            id=pending['admin_id'],
            is_active=True
        ).first()

        if not admin:
            request.session.flush()
            messages.error(
                request,
                "Your administrator account is unavailable."
            )
            return redirect('admin_login_page')

        request.session.flush()
        request.session['admin_id'] = admin.id
        request.session['admin_role'] = admin.role

        messages.success(request, "Admin login successful!")
        return redirect('category_page')

    return render(request, "Admin_OTP_Verification.html")


def admin_reg_page(request):
    return render(request, "Admin_Reg.html")


def admin_reg_save(request):
    messages.error(
        request,
        "Administrator registration is currently invitation-only."
    )
    return redirect(admin_reg_page)


# -----------------------------------------
# SUPER ADMIN - INVITATION MANAGEMENT
# -----------------------------------------

@super_admin_required
def invitations(request):

    invitation_list = AdminInvitation.objects.all().order_by(
        '-created_at'
    )

    new_code = request.session.pop(
        'new_invitation_code',
        None
    )

    return render(
        request,
        "Admin_Invitations.html",
        {
            'invitations': invitation_list,
            'new_code': new_code
        }
    )


@super_admin_required
def generate_invitation(request):

    if request.method != "POST":
        return redirect('invitations')

    admin_count = Admin_RegDB.objects.filter(
        role='ADMIN',
        is_active=True
    ).count()

    if admin_count >= 4:
        messages.error(
            request,
            "The maximum of 4 Standard Admin accounts has been reached."
        )
        return redirect('invitations')

    invitation_code = secrets.token_urlsafe(32)

    code_hash = hashlib.sha256(
        invitation_code.encode()
    ).hexdigest()

    AdminInvitation.objects.create(
        code_hash=code_hash,
        created_by=request.admin_user,
        expires_at=timezone.now() + timedelta(days=7)
    )

    request.session['new_invitation_code'] = invitation_code

    messages.success(
        request,
        "Invitation code generated successfully. Copy it now."
    )

    return redirect('invitations')


@super_admin_required
def revoke_invitation(request, invitation_id):

    if request.method != "POST":
        return redirect('invitations')

    invitation = get_object_or_404(
        AdminInvitation,
        id=invitation_id
    )

    if invitation.used_at:
        messages.error(
            request,
            "This invitation has already been used and cannot be revoked."
        )
        return redirect('invitations')

    if invitation.is_revoked:
        messages.warning(
            request,
            "This invitation has already been revoked."
        )
        return redirect('invitations')

    invitation.is_revoked = True
    invitation.save(update_fields=['is_revoked'])

    messages.success(
        request,
        "Invitation revoked successfully."
    )

    return redirect('invitations')

# -----------------------------------------
# SUPER ADMIN - ADMIN ACCOUNT MANAGEMENT
# -----------------------------------------

@super_admin_required
def admin_management(request):

    admins = Admin_RegDB.objects.filter(
        role='ADMIN'
    ).order_by('-id')

    return render(
        request,
        "Admin_Management.html",
        {'admins': admins}
    )


@super_admin_required
def toggle_admin_status(request, admin_id):

    if request.method != "POST":
        return redirect('admin_management')

    admin = get_object_or_404(
        Admin_RegDB,
        id=admin_id,
        role='ADMIN'
    )

    if admin.is_active:
        admin.is_active = False
        action = 'DEACTIVATE_ADMIN'
        description = f"Deactivated Standard Admin: {admin.email}"

    else:
        active_count = Admin_RegDB.objects.filter(
            role='ADMIN',
            is_active=True
        ).count()

        if active_count >= 4:
            messages.error(
                request,
                "Maximum of 4 active Standard Admins reached."
            )
            return redirect('admin_management')

        admin.is_active = True
        action = 'ACTIVATE_ADMIN'
        description = f"Activated Standard Admin: {admin.email}"

    admin.save(update_fields=['is_active'])

    AdminAuditLog.objects.create(
        admin=request.admin_user,
        action=action,
        description=description
    )

    messages.success(
        request,
        f"{admin.email} status updated successfully."
    )

    return redirect('admin_management')
# -----------------------------------------
# SUPER ADMIN - DELETE STANDARD ADMIN
# -----------------------------------------

@super_admin_required
def delete_admin(request, admin_id):

    if request.method != "POST":
        return redirect('admin_management')

    admin = get_object_or_404(
        Admin_RegDB,
        id=admin_id,
        role='ADMIN'
    )

    admin_email = admin.email

    try:
        admin.delete()

        AdminAuditLog.objects.create(
            admin=request.admin_user,
            action='DELETE_ADMIN',
            description=f"Deleted Standard Admin: {admin_email}"
        )

        messages.success(
            request,
            f"Administrator {admin_email} deleted successfully."
        )

    except ProtectedError:
        messages.error(
            request,
            "This administrator cannot be deleted because they created invitation records."
        )

    return redirect('admin_management')

# -----------------------------------------
# SUPER ADMIN - AUDIT LOGS
# -----------------------------------------

@super_admin_required
def audit_logs(request):

    logs = AdminAuditLog.objects.select_related(
        'admin'
    ).order_by('-created_at')

    return render(
        request,
        "Admin_Audit_Logs.html",
        {'logs': logs}
    )