import re
import hashlib
import secrets
import os
import json

from datetime import timedelta

from django.contrib.auth.hashers import make_password, check_password
from django.views.decorators.http import require_POST
from django.db import transaction
from django.utils import timezone
from django.core.mail import send_mail
from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse
from django.conf import settings
from django.contrib import messages
from django.core.validators import validate_email
from django.core.exceptions import ValidationError

from Adminsite.models import Admin_RegDB, AdminInvitation

from .models import (
    RegisterDB, Post, Like, Comment, Reply, UserProfile,
    CategoryDB, CategoryRequest
)


def front_page(request):
    if 'Username' not in request.session:
        return redirect('user_login_page')

    username = request.session.get('Username')
    user = RegisterDB.objects.filter(username=username).first()

    if not user:
        request.session.flush()
        messages.error(request, "Please sign in again.")
        return redirect('user_login_page')

    items = Post.objects.all().order_by('-created_at').prefetch_related(
        'comment_set__user',
        'comment_set__replies__user',
        'like_set'
    )
    data = CategoryDB.objects.all()

    return render(request, "Front.html", {
        'data': data,
        'items': items,
        'user': user
    })


def save_request(request):
    if request.method == "POST":
        if 'Username' not in request.session:
            return redirect('user_login_page')

        user = RegisterDB.objects.filter(
            username=request.session.get('Username')
        ).first()

        if not user:
            return redirect('user_login_page')

        cnm = request.POST.get('category_name', '').strip()
        cim = request.FILES.get('category_image')

        if not cnm or not cim:
            messages.error(request, "Please enter a category name and image.")
            return redirect('front_page')

        CategoryRequest.objects.create(user=user, name=cnm, image=cim)
        messages.success(request, "Category request submitted successfully.")
        return redirect('front_page')

    return redirect('front_page')


def user_login_page(request):
    if 'Username' in request.session:
        username = request.session.get('Username')

        if RegisterDB.objects.filter(
            username=username,
            is_active=True
        ).exists():
            return redirect('front_page')

        request.session.flush()

    return render(request, "User_Loginpage.html")



def login(request):
    if request.method != "POST":
        return redirect('user_login_page')

    l_name = request.POST.get('lo_name', '').strip()
    l_pwd = request.POST.get('lo_pass', '')

    if not l_name or not l_pwd:
        messages.error(request, "Please enter both username and password.")
        return redirect('user_login_page')

    user = RegisterDB.objects.filter(
        username=l_name,
        is_active=True
    ).first()

    if not user:
        messages.error(
            request,
            "Invalid username or password. Please try again."
        )
        return redirect('user_login_page')

    # Check whether the account is temporarily locked
    if user.locked_until and timezone.now() < user.locked_until:
        remaining_minutes = max(
            1,
            int((user.locked_until - timezone.now()).total_seconds() // 60) + 1
        )

        messages.error(
            request,
            f"Account temporarily locked. Try again in approximately "
            f"{remaining_minutes} minutes."
        )
        return redirect('user_login_page')

    # Clear expired lockout
    if user.locked_until and timezone.now() >= user.locked_until:
        user.failed_login_attempts = 0
        user.locked_until = None
        user.save(update_fields=[
            'failed_login_attempts',
            'locked_until'
        ])

    # Verify hashed password
    password_valid = check_password(l_pwd, user.password)

    # Support existing plain-text passwords
    if not password_valid and user.password == l_pwd:
        password_valid = True

        # Upgrade old password to a secure hash
        user.password = make_password(l_pwd)
        user.save(update_fields=['password'])

    # Handle incorrect password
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
                f"Invalid username or password. "
                f"{remaining_attempts} attempts remaining."
            )

        return redirect('user_login_page')

    # Reset failed attempts after correct password
    user.failed_login_attempts = 0
    user.locked_until = None
    user.save(update_fields=[
        'failed_login_attempts',
        'locked_until'
    ])

    if not user.email:
        messages.error(
            request,
            "Your account does not have an email address. Contact support."
        )
        return redirect('user_login_page')

    # Generate a six-digit OTP
    otp = str(secrets.randbelow(900000) + 100000)

    request.session.cycle_key()

    request.session['pending_user_otp'] = {
        'username': user.username,
        'otp_hash': hashlib.sha256(otp.encode()).hexdigest(),
        'expires_at': (
            timezone.now() +
            timedelta(minutes=settings.OTP_EXPIRY_MINUTES)
        ).timestamp(),
        'attempts': 0
    }

    # Send OTP to registered email
    try:
        send_mail(
            'Discussion Forum - Login Verification Code',
            f'Your login verification code is {otp}. '
            f'It expires in {settings.OTP_EXPIRY_MINUTES} minutes.',
            settings.DEFAULT_FROM_EMAIL,
            [user.email],
            fail_silently=False
        )

    except Exception:
        request.session.pop('pending_user_otp', None)

        messages.error(
            request,
            "Unable to send the verification code. Please try again."
        )
        return redirect('user_login_page')

    messages.success(
        request,
        "A verification code has been sent to your registered email."
    )

    return redirect('verify_user_otp')



def verify_user_otp(request):
    pending = request.session.get('pending_user_otp')

    if not pending:
        messages.error(request, "Please sign in first.")
        return redirect('user_login_page')

    if request.method == "POST":
        otp_entered = request.POST.get('otp', '').strip()

        if timezone.now().timestamp() > pending['expires_at']:
            request.session.pop('pending_user_otp', None)
            messages.error(
                request,
                "The verification code has expired. Please sign in again."
            )
            return redirect('user_login_page')

        if pending['attempts'] >= 5:
            request.session.pop('pending_user_otp', None)
            messages.error(
                request,
                "Too many incorrect attempts. Please sign in again."
            )
            return redirect('user_login_page')

        if not otp_entered.isdigit() or len(otp_entered) != 6:
            pending['attempts'] += 1
            request.session['pending_user_otp'] = pending
            messages.error(request, "Enter a valid six-digit code.")
            return redirect('verify_user_otp')

        entered_hash = hashlib.sha256(otp_entered.encode()).hexdigest()

        if not secrets.compare_digest(
            entered_hash,
            pending['otp_hash']
        ):
            pending['attempts'] += 1
            request.session['pending_user_otp'] = pending

            if pending['attempts'] >= 5:
                request.session.pop('pending_user_otp', None)
                messages.error(
                    request,
                    "Too many incorrect attempts. Please sign in again."
                )
                return redirect('user_login_page')

            messages.error(request, "Incorrect verification code.")
            return redirect('verify_user_otp')

        user = RegisterDB.objects.filter(
            username=pending['username'],
            is_active=True
        ).first()

        if not user:
            request.session.flush()
            messages.error(request, "Your account is unavailable.")
            return redirect('user_login_page')

        request.session.flush()
        request.session['Username'] = user.username

        messages.success(request, "Login successful!")
        return redirect('front_page')

    return render(request, "User_OTP_Verification.html")


def reg_page(request):
    return render(request, "User_Registrationpage.html")


def valid_gmail(email):
    try:
        validate_email(email)
        return email.lower().endswith('@gmail.com')
    except ValidationError:
        return False


def password_errors(password, username='', email='', phone=''):
    errors = []

    if len(password) < 10:
        errors.append("Password must contain at least 10 characters.")

    if not re.search(r'[A-Z]', password):
        errors.append("Password must contain at least one uppercase letter.")

    if not re.search(r'[a-z]', password):
        errors.append("Password must contain at least one lowercase letter.")

    if not re.search(r'[0-9]', password):
        errors.append("Password must contain at least one number.")

    if not re.search(r'[^A-Za-z0-9]', password):
        errors.append("Password must contain at least one special character.")

    if re.search(r'(.)\1{3,}', password):
        errors.append("Password must not contain four or more repeated characters.")

    common_passwords = [
        'password', 'password123', '12345678',
        'qwerty', 'qwerty123', 'admin123',
        'letmein', 'welcome123'
    ]

    if any(item in password.lower() for item in common_passwords):
        errors.append("This password is too common. Choose a stronger password.")

    sequences = [
        '0123', '1234', '2345', '3456', '4567',
        '5678', '6789', '9876', '8765', '7654',
        '6543', '5432', '4321',
        'abcd', 'bcde', 'cdef', 'defg',
        'dcba', 'edcb', 'fedc'
    ]

    if any(sequence in password.lower() for sequence in sequences):
        errors.append("Password must not contain predictable sequences.")

    if username and len(username) >= 3:
        if username.lower() in password.lower():
            errors.append("Password must not contain your username.")

    if email:
        email_name = email.split('@')[0].lower()
        if len(email_name) >= 3 and email_name in password.lower():
            errors.append("Password must not contain your email username.")

    if phone and len(phone) == 10 and phone.isdigit():
        for i in range(len(phone) - 3):
            number_sequence = phone[i:i + 4]

            if number_sequence in password:
                errors.append(
                    "Password must not contain four-digit sequences from your phone number."
                )
                break

    return errors



def reg_save(request):
    if request.method != "POST":
        return redirect('reg_page')

    account_role = request.POST.get('account_role', 'USER').strip().upper()

    f_name = request.POST.get('reg_name', '').strip()
    u_name = request.POST.get('reg_uname', '').strip()
    mob = request.POST.get('reg_mob', '').strip()
    mail = request.POST.get('reg_mail', '').strip()
    pwd = request.POST.get('reg_pass', '')
    invitation_code = request.POST.get('invitation_code', '').strip()

    # Preserve submitted fields except the password
    form_data = {
        'reg_name': f_name,
        'reg_uname': u_name,
        'reg_mob': mob,
        'reg_mail': mail,
        'account_role': account_role,
        'invitation_code': invitation_code,
    }

    def show_registration_errors(errors, invalid_fields=None):
        for error in errors:
            messages.error(request, error)

        data = form_data.copy()

        for field in (invalid_fields or []):
            data[field] = ''

        return render(
            request,
            'User_Registrationpage.html',
            {'form_data': data}
        )

    if account_role not in ['USER', 'ADMIN']:
        return show_registration_errors(
            ["Invalid account type selected."],
            ['account_role']
        )

    # ADMIN REGISTRATION
    if account_role == 'ADMIN':

        errors = []
        invalid_fields = []

        if not mail:
            errors.append("Please enter your Gmail address.")
            invalid_fields.append('reg_mail')

        elif not valid_gmail(mail):
            errors.append(
                "Please enter a valid Gmail address ending in @gmail.com."
            )
            invalid_fields.append('reg_mail')

        if not pwd:
            errors.append("Please enter a password.")

        else:
            password_validation = password_errors(pwd, email=mail)

            if password_validation:
                errors.extend(password_validation)

        if not invitation_code:
            errors.append("Please enter your admin invitation code.")
            invalid_fields.append('invitation_code')

        if mail and Admin_RegDB.objects.filter(email__iexact=mail).exists():
            errors.append("An administrator with this email already exists.")
            invalid_fields.append('reg_mail')

        if errors:
            return show_registration_errors(errors, invalid_fields)

        code_hash = hashlib.sha256(
            invitation_code.encode()
        ).hexdigest()

        try:
            with transaction.atomic():

                invitation = AdminInvitation.objects.select_for_update().filter(
                    code_hash=code_hash,
                    is_revoked=False,
                    used_at__isnull=True,
                    expires_at__gt=timezone.now()
                ).first()

                if not invitation:
                    return show_registration_errors(
                        ["Invalid, expired, revoked or already-used invitation code."],
                        ['invitation_code']
                    )

                admin_count = Admin_RegDB.objects.filter(
                    role='ADMIN',
                    is_active=True
                ).count()

                if admin_count >= 3:
                    return show_registration_errors([
                        "The maximum of 3 active Standard Admin accounts has been reached."
                    ])

                new_admin = Admin_RegDB.objects.create(
                    email=mail,
                    password=make_password(pwd),
                    role='ADMIN',
                    is_active=True
                )

                invitation.used_at = timezone.now()
                invitation.used_by = new_admin
                invitation.save(update_fields=['used_at', 'used_by'])

            messages.success(
                request,
                "Admin registration successful. Please sign in through Admin Login."
            )
            return redirect('admin_login_page')

        except Exception:
            return show_registration_errors([
                "Admin registration could not be completed. Please try again."
            ])

    # NORMAL USER REGISTRATION

    errors = []
    invalid_fields = []

    if not f_name:
        errors.append("Please enter your full name.")
        invalid_fields.append('reg_name')

    if not u_name:
        errors.append("Please enter a username.")
        invalid_fields.append('reg_uname')

    if not mob:
        errors.append("Please enter your mobile number.")
        invalid_fields.append('reg_mob')

    if not mail:
        errors.append("Please enter your Gmail address.")
        invalid_fields.append('reg_mail')

    if not pwd:
        errors.append("Please enter a password.")

    # Full name validation
    if f_name and not re.fullmatch(
        r"[A-Za-z]+(?:[ '-][A-Za-z]+)*", f_name
    ):
        errors.append(
            "Full name must contain letters only. Numbers and other symbols are not allowed."
        )
        invalid_fields.append('reg_name')

    # Username validation
    if u_name and not re.fullmatch(
        r'(?=.*[A-Za-z])[A-Za-z0-9_.-]+', u_name
    ):
        errors.append(
            "Username must contain at least one letter. Numbers, dots, underscores and hyphens are allowed."
        )
        invalid_fields.append('reg_uname')

    # Duplicate username
    if u_name and RegisterDB.objects.filter(
        username__iexact=u_name
    ).exists():
        errors.append(
            "This username is already taken. Please choose another one."
        )
        invalid_fields.append('reg_uname')

    # Gmail validation
    if mail and not valid_gmail(mail):
        errors.append(
            "Please enter a valid Gmail address ending in @gmail.com."
        )
        invalid_fields.append('reg_mail')

    # Duplicate email
    if mail and RegisterDB.objects.filter(
        email__iexact=mail
    ).exists():
        errors.append("This Gmail address is already registered.")
        invalid_fields.append('reg_mail')

    # Phone validation
    if mob and not re.fullmatch(r'[0-9]{10}', mob):
        errors.append("Phone number must contain exactly 10 digits.")
        invalid_fields.append('reg_mob')

    # Password validation
    if pwd:
        password_validation = password_errors(
            pwd,
            username=u_name,
            email=mail,
            phone=mob
        )

        if password_validation:
            errors.extend(password_validation)

    # Return the form with valid fields preserved
    if errors:
        return show_registration_errors(errors, invalid_fields)

    # Create account only when all validations pass
    RegisterDB.objects.create(
        full_name=f_name,
        username=u_name,
        email=mail,
        phone=mob,
        password=make_password(pwd)
    )

    messages.success(request, "Registration successful. Please sign in.")
    return redirect('user_login_page')


def profile_page(request):
    if 'Username' not in request.session:
        return redirect('user_login_page')

    username = request.session.get('Username')
    user = RegisterDB.objects.filter(username=username).first()

    if not user:
        request.session.flush()
        return redirect('user_login_page')

    user_profile, created = UserProfile.objects.get_or_create(user=user)
    categories = CategoryDB.objects.all()

    if request.method == 'POST':
        user_profile.bio = request.POST.get('bio')
        user_profile.place = request.POST.get('place')
        user_profile.gender = request.POST.get('gender')
        user_profile.save()

        messages.success(request, "Profile updated successfully!")
        return redirect('profile_page')

    posts = Post.objects.filter(user=user).order_by('-created_at')
    friends = RegisterDB.objects.exclude(username=username)

    return render(request, "Profile_Page.html", {
        'user': user,
        'user_profile': user_profile,
        'posts': posts,
        'friends': friends,
        'categories': categories,
    })


def upload_profile(request):
    if request.method == "POST" and request.FILES.get('profile_image'):
        user = RegisterDB.objects.filter(
            username=request.session.get('Username')
        ).first()

        if not user:
            return JsonResponse({'error': 'User not found'}, status=400)

        if user.profile_image:
            old_image_path = os.path.join(
                settings.MEDIA_ROOT, str(user.profile_image)
            )
            if os.path.exists(old_image_path):
                os.remove(old_image_path)

        user.profile_image = request.FILES['profile_image']
        user.save()

        return JsonResponse({'profile_image_url': user.profile_image.url})

    return JsonResponse({'error': 'Invalid request'}, status=400)


def upload_cover(request):
    if request.method == "POST" and request.FILES.get('cover_photo'):
        user = RegisterDB.objects.filter(
            username=request.session.get('Username')
        ).first()

        if not user:
            return JsonResponse({'error': 'User not found'}, status=400)

        if user.cover_photo:
            old_cover_path = os.path.join(
                settings.MEDIA_ROOT, str(user.cover_photo)
            )
            if os.path.exists(old_cover_path):
                os.remove(old_cover_path)

        user.cover_photo = request.FILES['cover_photo']
        user.save()

        return JsonResponse({'cover_photo_url': user.cover_photo.url})

    return JsonResponse({'error': 'Invalid request'}, status=400)


def create_post(request):
    if request.method == "POST":
        user = RegisterDB.objects.filter(
            username=request.session.get('Username')
        ).first()

        if not user:
            return redirect('user_login_page')

        category_id = request.POST.get("category")
        caption = request.POST.get('caption')
        image = request.FILES.get('image')
        video = request.FILES.get('video')

        if not caption and not image and not video:
            messages.error(request, "Post cannot be empty.")
            return redirect('profile_page')

        category = get_object_or_404(CategoryDB, id=category_id)

        Post.objects.create(
            user=user,
            caption=caption,
            image=image,
            video=video,
            category=category
        )

        return redirect('profile_page')

    return JsonResponse({"error": "Invalid request"}, status=400)


def like_post(request, post_id):
    if request.method != "POST":
        return JsonResponse({'error': 'Invalid request'}, status=400)

    if 'Username' not in request.session:
        return JsonResponse({'error': 'Please login first.'}, status=401)

    post = get_object_or_404(Post, id=post_id)
    user = RegisterDB.objects.filter(
        username=request.session.get('Username')
    ).first()

    if not user:
        return JsonResponse({'error': 'User not found.'}, status=400)

    like, created = Like.objects.get_or_create(post=post, user=user)

    if not created:
        like.delete()

    return JsonResponse({
        'like_count': post.like_set.count(),
        'liked': created
    })


def add_comment(request, post_id):
    if request.method != "POST":
        return JsonResponse({'error': 'Invalid request'}, status=400)

    if 'Username' not in request.session:
        return JsonResponse({'error': 'Please login first.'}, status=401)

    post = get_object_or_404(Post, id=post_id)
    user = RegisterDB.objects.filter(
        username=request.session.get('Username')
    ).first()

    if not user:
        return JsonResponse({'error': 'User not found.'}, status=400)

    try:
        data = json.loads(request.body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({'error': 'Invalid data.'}, status=400)

    comment_text = data.get('comment', '').strip()

    if not comment_text:
        return JsonResponse({'error': 'Comment cannot be empty.'}, status=400)

    comment = Comment.objects.create(
        post=post,
        user=user,
        text=comment_text
    )

    return JsonResponse({
        'comment_id': comment.id,
        'comment_user': user.full_name or user.username,
        'comment_text': comment.text,
        'comment_count': post.comment_set.count()
    })


def add_reply(request, comment_id):
    if request.method != "POST":
        return JsonResponse({'error': 'Invalid request'}, status=400)

    if 'Username' not in request.session:
        return JsonResponse({'error': 'Please login first.'}, status=401)

    comment = get_object_or_404(Comment, id=comment_id)

    user = RegisterDB.objects.filter(
        username=request.session.get('Username')
    ).first()

    if not user:
        return JsonResponse({'error': 'User not found.'}, status=400)

    try:
        data = json.loads(request.body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({'error': 'Invalid data.'}, status=400)

    reply_text = data.get('reply', '').strip()

    if not reply_text:
        return JsonResponse({'error': 'Reply cannot be empty.'}, status=400)

    reply = Reply.objects.create(
        comment=comment,
        user=user,
        text=reply_text
    )

    return JsonResponse({
        'reply_id': reply.id,
        'reply_user': user.full_name or user.username,
        'reply_text': reply.text
    })


def user_profile(request, username):
    user = RegisterDB.objects.filter(username=username).first()

    if not user:
        messages.error(request, "User not found.")
        return redirect('profile_page')

    user_profile, created = UserProfile.objects.get_or_create(user=user)
    posts = Post.objects.filter(user=user).order_by('-created_at')

    return render(request, "User_Profile.html", {
        'user': user,
        'user_profile': user_profile,
        'posts': posts
    })


def logout(request):
    if request.method == "POST":
        request.session.flush()

    return redirect('user_login_page')


def category_page(request, c_id):
    if 'Username' not in request.session:
        return redirect('user_login_page')

    username = request.session.get('Username')
    user = RegisterDB.objects.filter(username=username).first()

    if not user:
        request.session.flush()
        return redirect('user_login_page')

    category = get_object_or_404(CategoryDB, id=c_id)

    posts = Post.objects.filter(
        category=category
    ).select_related('user').prefetch_related(
        'comment_set__user',
        'comment_set__replies__user',
        'like_set'
    ).order_by('-created_at')

    return render(request, "Category.html", {
        'data': category,
        'posts': posts,
        'user': user
    })
@require_POST
def delete_post(request, post_id):
    username = request.session.get('Username')

    if not username:
        messages.error(request, "Please log in to continue.")
        return redirect('user_login_page')

    user = get_object_or_404(RegisterDB, username=username)
    post = get_object_or_404(Post, id=post_id)

    # Allow deletion only by the post owner
    if post.user != user:
        messages.error(request, "You are not allowed to delete this post.")
        return redirect('front_page')

    post.delete()

    messages.success(request, "Your post has been deleted successfully.")
    return redirect('profile_page')
def welcome_page(request):
    return render(request, 'Welcome.html')