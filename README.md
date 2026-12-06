Discussion Forum – Secure Web Development

1. Project Overview

This project is a web-based Discussion Forum developed using Python and Django. The main purpose of the application is to provide a platform where users can share their thoughts, discuss different topics and interact with other users.

Users can register, log in, create posts using text, images or videos, like posts, add comments and reply to other users. They can also manage their profiles and submit requests for new categories.

The application includes an administrative section with two roles: Super Admin and Standard Admin. Standard Admins have access to the regular administrative functions, while Super Admins have additional permissions to manage Standard Admin accounts and access administrative audit logs.

The main focus of this project is to provide discussion forum functionality while including security features that help protect user accounts, restrict unauthorised access and control administrative permissions.

2. Features and Security Objectives

Main Features

User Features

Register and log in to an account.

Complete OTP verification during login.

Create posts using text, images or videos.

Like posts, add comments and reply to comments.

Manage profile and cover images.

Submit requests for new categories.

Delete their own posts.

Log out of their accounts.

Standard Admin Features

Add, display, edit and delete categories.

Display registered users.

View category requests.

Accept and delete category requests.

Super Admin Features

Access the regular administrative functions.

Generate invitation tokens for Standard Admin registration.

Revoke invitation tokens.

Activate, deactivate and delete Standard Admin accounts.

View administrative audit logs.

Security Objectives

The application includes security measures to improve account protection and prevent unauthorised actions. These include password hashing, OTP verification, account lockout, registration validation, role-based access control, CSRF protection, invitation token security, audit logging and post ownership verification.

3. Project Structure

The project is divided into two main Django applications: Website and Adminsite.

The Forum/ folder contains the main Django project configuration. The Website/ application handles user registration, login, profiles, posts and user interactions. Its models.py file contains the database models related to users, posts, comments, replies and categories. The views.py file handles user-related application functionality, while urls.py contains the URL routes for the Website application. The templates/ folder contains the HTML pages used by the user interface.

The Adminsite/ application handles administrative functionality. Its models.py file contains the administrative database models, while views.py handles category management, administrator functions and audit logging. The urls.py file contains the URL routes for the Adminsite application, and the templates/ folder contains the HTML pages used by the admin interface.

The manage.py file is used to run Django management commands and start the development server. The db.sqlite3 file is the SQLite database used to store application records, if included in the repository. The media/ directory stores uploaded images and videos, depending on the local configuration.

4. Setup and Installation

The following steps can be used to set up the project locally.

Step 1: Clone the repository

git clone https://github.com/alvinjiji-blip/Discussion-Forum-Secure-Web-Dev.git

Step 2: Open the project folder

cd Discussion-Forum-Secure-Web-Dev

Step 3: Create a virtual environment

python -m venv .venv

Step 4: Activate the virtual environment

For Windows PowerShell:

.\.venv\Scripts\Activate.ps1

Step 5: Install dependencies

If a requirements.txt file is included in the repository, install the listed dependencies using:

pip install -r requirements.txt

Otherwise, install the required project dependencies separately.

Step 6: Configure the application

Check the Django project settings before running the application. Configure the database, secret key, allowed hosts and media settings for the local environment.

Keep secret keys and other sensitive configuration details out of a public repository.

Step 7: Apply database migrations

python manage.py migrate

Step 8: Start the development server

python manage.py runserver

Step 9: Open the application

Visit the following address in your browser:

http://127.0.0.1:8000/

5. Usage Guidelines

User Registration and Login

Open the application in a browser and register a new user account by providing the required details. After registration, log in using the registered account credentials. Enter the OTP displayed in the development terminal to complete login verification.

Using the Discussion Forum

After logging in, users can access the discussion feed and create posts using text, images or videos. They can like posts and interact with other users through comments and replies. Users can also visit their profile page to manage profile and cover images, submit category requests and delete their own posts.

Administrative Access

Administrators log in through the admin login section and complete OTP verification. Standard Admins can access category management, registered user display and category request functions.

Super Admins have additional access to invitation token generation and revocation, Standard Admin account management and audit logs.

Note: The development email configuration displays OTP codes in the terminal rather than sending them to an actual email address.

6. Security Improvements

Several security features were included during the development of this application to improve account protection and prevent unauthorised access.

Password Hashing: Django's make_password() and check_password() functions are used to hash passwords and verify login credentials. This prevents passwords from being stored as plain text. The user login process also supports upgrading existing plain-text passwords to hashed passwords after a successful login.

OTP Verification: A six-digit OTP is required during login for Registered Users, Standard Admins and Super Admins. The OTP expires after five minutes and is stored as a hash in the session. The number of incorrect OTP attempts is restricted. This provides an additional verification step after password authentication.

Account Lockout: The login system restricts repeated unsuccessful password attempts. After five incorrect password attempts, the account is temporarily locked for 15 minutes. This helps reduce repeated password-guessing attempts.

Registration Validation: Registration details are checked before an account is created. Email addresses must have a valid format and use Gmail. Phone numbers must contain exactly 10 digits. Full names are restricted to letters, spaces, apostrophes and hyphens. Usernames are checked for allowed characters, must contain at least one letter and must be unique regardless of letter case. Passwords must contain at least 10 characters, including uppercase and lowercase letters, a number and a special character. Common passwords, repeated or predictable sequences, passwords containing parts of the username or email, and passwords containing a four-digit sequence from the phone number are also rejected.

Role-Based Access Control: The application separates administrative permissions between Standard Admin and Super Admin accounts. Protected views use access checks to restrict functions according to the administrator's role. Super Admin-only functions include managing Standard Admin accounts, generating and revoking invitation tokens, and viewing audit logs.

CSRF Protection: Django's CSRF middleware is enabled, and CSRF tokens are included in applicable forms. This helps prevent unauthorised cross-site form submissions.

Invitation Token Security: Standard Admin registration requires an invitation token generated by the Super Admin. Invitation tokens are stored as hashes rather than plain text and have a seven-day validity period. Used and revoked invitations are excluded from the registration lookup. The system also limits the number of active Standard Admin accounts to three.

Audit Logging: Selected administrative actions are recorded with details, administrator information and timestamps. These include category creation, updating and deletion, deleting users, handling category requests, and activating, deactivating or deleting Standard Admin accounts. Access to the audit log is restricted to the Super Admin.

Post Ownership Verification: The post deletion function requires an authenticated user and accepts POST requests only. It also checks post ownership before deletion, ensuring that users can only delete their own posts.

These measures were included to improve the security of user accounts, administrative functions and user-generated content.

7. Testing Process

Testing was carried out during development to check the functionality of the application and verify some of its security controls.

Functional and Security Testing

Registered user passwords were checked to confirm that they were stored using Django's PBKDF2 hashing format. Successful and unsuccessful OTP verification were tested, along with OTP expiry after five minutes. Account lockout was tested for user and admin login after five unsuccessful password attempts, confirming the 15-minute lockout.

Post deletion was tested to confirm that users could delete their own posts but could not delete posts belonging to other users. Role-based access was also checked by testing whether a Standard Admin could access the Super Admin audit logs. The Standard Admin was redirected away from the restricted audit log page.

CSRF protection was tested by submitting a POST request without a valid CSRF token. Django rejected the request with a 403 Forbidden response.

Registration validation functions were checked using invalid input examples, including invalid email addresses, phone numbers, full names and weak passwords. Username and email uniqueness checks were also inspected.

Invitation token storage was checked to confirm that tokens were stored as hashes. A revoked invitation was also checked to confirm that it was excluded from the registration lookup. Existing administrative audit log records were inspected to verify that actions had been recorded.

Static Application Security Testing

Bandit was used to perform Static Application Security Testing (SAST) on the Website and Adminsite applications.

Command used:

bandit -r Website Adminsite

The scan examined 1,611 lines of code and reported zero high, medium or low severity issues. It also reported zero issues across all three confidence levels, with no files skipped.

The results show that Bandit did not identify security issues in the scanned code. However, this does not guarantee that the application is completely free from vulnerabilities.

8. Contributions and References

This project was developed as part of the Secure Web Development coursework.

Python was used as the main programming language, while Django was used as the web framework to develop the application and handle database operations, authentication and other application functionality. HTML and CSS were used to develop the user interface, and JavaScript was used for interactive functionality. SQLite was used as the database during development.

Git and GitHub were used to track changes and maintain the project throughout development. Bandit was used to perform static security scanning.

The following official documentation was referred to during development:

Python: https://www.python.org/doc/

Django: https://docs.djangoproject.com/

Bandit: https://bandit.readthedocs.io/

OWASP: https://owasp.org/www-project-top-ten/
