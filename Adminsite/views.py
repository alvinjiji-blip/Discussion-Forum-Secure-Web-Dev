
from django.shortcuts import render, redirect, get_object_or_404
from Website.models import CategoryDB, RegisterDB, CategoryRequest
from django.utils.datastructures import MultiValueDictKeyError
from django.core.files.storage import FileSystemStorage
from django.contrib import messages
from .models import Admin_RegDB


def category_page(request):
    return render(request, "Add_Category.html")


def save_category(request):
    if request.method == "POST":
        c_name = request.POST.get('cat_name', '').strip()
        c_img = request.FILES.get('cat_image')

        if not c_name:
            messages.error(request, "Please enter a category name.")
            return redirect(category_page)

        if CategoryDB.objects.filter(Cat_Name__iexact=c_name).exists():
            messages.warning(request, "Category already exists! Please choose a different name.")
            return redirect(category_page)

        if not c_img:
            messages.error(request, "Please select a category image.")
            return redirect(category_page)

        CategoryDB.objects.create(Cat_Name=c_name, Cat_Image=c_img)
        messages.success(request, "Category added successfully!")
        return redirect(category_page)

    return redirect(category_page)


def edit_category(request, c_id):
    data = get_object_or_404(CategoryDB, id=c_id)
    return render(request, "Edit_Category.html", {'data': data})


def display_category(request):
    data = CategoryDB.objects.all()
    return render(request, "Display_Category.html", {'data': data})


def display_users(request):
    users = RegisterDB.objects.all()
    return render(request, "Display_User.html", {'users': users})


def display_request(request):
    req = CategoryRequest.objects.all().order_by('-created_at')
    return render(request, "Category_Requests.html", {'req': req})


def accept_req(request, req_id):
    category_request = get_object_or_404(CategoryRequest, id=req_id)

    if CategoryDB.objects.filter(Cat_Name__iexact=category_request.name).exists():
        messages.warning(request, "This category already exists.")
        return redirect(display_request)

    CategoryDB.objects.create(
        Cat_Name=category_request.name,
        Cat_Image=category_request.image.name
    )

    category_request.delete()

    messages.success(request, "Category accepted and added successfully!")
    return redirect(display_request)


def update_category(request, c_id):
    if request.method == "POST":
        cn = request.POST.get('cat_name')
        category = get_object_or_404(CategoryDB, id=c_id)

        try:
            ima = request.FILES['cat_image']
            fs = FileSystemStorage()
            file = fs.save(ima.name, ima)
        except MultiValueDictKeyError:
            file = category.Cat_Image

        category.Cat_Name = cn
        category.Cat_Image = file
        category.save()

    return redirect(display_category)


def delete_category(request, c_id):
    CategoryDB.objects.filter(id=c_id).delete()
    return redirect(display_category)


def delete_user(request, user_id):
    RegisterDB.objects.filter(id=user_id).delete()
    messages.success(request, "User deleted successfully.")
    return redirect('display_users')


def delete_req(request, user_id):
    CategoryRequest.objects.filter(id=user_id).delete()
    messages.success(request, "Request deleted successfully.")
    return redirect(display_request)


def admin_login_page(request):
    return render(request, "Admin_Login.html")


def admin_login(request):
    if request.method == "POST":
        l_name = request.POST.get('lo_mail')
        l_pwd = request.POST.get('lo_pass')

        user = Admin_RegDB.objects.filter(
            email=l_name,
            password=l_pwd
        ).first()

        if user:
            request.session['Username'] = l_name
            request.session['Password'] = l_pwd
            return redirect(category_page)

        messages.error(request, "Invalid email or password.")
        return redirect(admin_login_page)

    return redirect(admin_login_page)


def admin_reg_page(request):
    return render(request, "Admin_Reg.html")


def admin_reg_save(request):
    if request.method == "POST":
        mail = request.POST.get('reg_mail')
        pwd = request.POST.get('reg_pass')

        obj = Admin_RegDB(email=mail, password=pwd)
        obj.save()

        messages.success(request, "Admin registered successfully.")
        return redirect(admin_reg_page)

    return redirect(admin_reg_page)
