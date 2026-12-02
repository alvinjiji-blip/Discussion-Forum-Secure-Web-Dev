import hashlib

from django.contrib.auth.hashers import make_password
from django.db import transaction
from django.utils import timezone

from Adminsite.models import Admin_RegDB, AdminInvitation
from django.shortcuts import render, redirect, get_object_or_404
from .models import (
    RegisterDB, Post, Like, Comment, Reply, UserProfile,
    CategoryDB, CategoryRequest
)
from django.http import JsonResponse
from django.conf import settings
from django.contrib import messages
import os
import json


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

        if RegisterDB.objects.filter(username=username).exists():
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
        password=l_pwd
    ).first()

    if user:
        request.session.flush()
        request.session['Username'] = user.username
        return redirect('front_page')

    messages.error(request, "Invalid username or password. Please try again.")
    return redirect('user_login_page')


def reg_page(request):
    return render(request, "User_Registrationpage.html")


def reg_save(request):
    if request.method != "POST":
        return redirect('reg_page')

    account_role = request.POST.get('account_role', 'USER').strip().upper()

    f_name = request.POST.get('reg_name', '').strip()
    u_name = request.POST.get('reg_uname', '').strip()
    mob = request.POST.get('reg_mob', '').strip()
    mail = request.POST.get('reg_mail', '').strip()
    pwd = request.POST.get('reg_pass', '')

    # Reject unexpected role values
    if account_role not in ['USER', 'ADMIN']:
        messages.error(request, "Invalid account type selected.")
        return redirect('reg_page')

    # ADMIN REGISTRATION
    if account_role == 'ADMIN':

        invitation_code = request.POST.get('invitation_code', '').strip()

        if not mail or not pwd or not invitation_code:
            messages.error(
                request,
                "Please enter your email, password and admin invitation code."
            )
            return redirect('reg_page')

        if Admin_RegDB.objects.filter(email=mail).exists():
            messages.error(request, "An administrator with this email already exists.")
            return redirect('reg_page')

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
                    messages.error(
                        request,
                        "Invalid, expired, revoked or already-used invitation code."
                    )
                    return redirect('reg_page')

                admin_count = Admin_RegDB.objects.filter(
                    role='ADMIN',
                    is_active=True
                ).count()

                if admin_count >= 4:
                    messages.error(
                        request,
                        "The maximum of 4 active Standard Admin accounts has been reached."
                    )
                    return redirect('reg_page')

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
            messages.error(
                request,
                "Admin registration could not be completed. Please try again."
            )
            return redirect('reg_page')

    # NORMAL USER REGISTRATION
    if not f_name or not u_name or not pwd:
        messages.error(request, "Please fill in all required fields.")
        return redirect('reg_page')

    if RegisterDB.objects.filter(username=u_name).exists():
        messages.error(request, "Username already exists.")
        return redirect('reg_page')

    RegisterDB.objects.create(
        full_name=f_name,
        username=u_name,
        email=mail,
        phone=mob,
        password=pwd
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
