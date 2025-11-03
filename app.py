import os
import json
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash
from flask import Flask, render_template, request, redirect, url_for, flash, session
from datetime import datetime

# Create the Flask app
app = Flask(__name__)
app.secret_key = os.environ.get("SESSION_SECRET", "admin-dashboard-secret-key-2024")

# Upload configuration
UPLOAD_FOLDER = 'static/assets/uploads'
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

# Create upload directory if it doesn't exist
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# Simple admin credentials storage
ADMIN_CREDENTIALS = {
    'username': 'admin',
    'password_hash': generate_password_hash('admin123')
}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def load_data():
    """Load portfolio data from JSON file"""
    try:
        with open('data.json', 'r', encoding='utf-8') as file:
            return json.load(file)
    except FileNotFoundError:
        return {}

def save_data(data):
    """Save portfolio data to JSON file"""
    with open('data.json', 'w', encoding='utf-8') as file:
        json.dump(data, file, ensure_ascii=False, indent=2)

def is_logged_in():
    """Check if admin is logged in"""
    return 'admin_logged_in' in session and session['admin_logged_in']

def save_admin_password(new_password):
    """Save new admin password"""
    global ADMIN_CREDENTIALS
    ADMIN_CREDENTIALS['password_hash'] = generate_password_hash(new_password)

def save_message(name, email, message):
    """Save contact message to JSON file"""
    data = load_data()
    if 'messages' not in data:
        data['messages'] = []
    
    # Generate new message ID
    message_ids = [m.get('id', 0) for m in data.get('messages', [])]
    new_id = max(message_ids) + 1 if message_ids else 1
    
    new_message = {
        'id': new_id,
        'name': name,
        'email': email,
        'message': message,
        'date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'read': False
    }
    
    data['messages'].append(new_message)
    save_data(data)
    return new_id

def get_unread_messages_count():
    """Get count of unread messages"""
    data = load_data()
    messages = data.get('messages', [])
    return len([m for m in messages if not m.get('read', False)])

def track_visitor():
    """Track visitor and save to data"""
    data = load_data()
    if 'visitors' not in data:
        data['visitors'] = {'total': 0, 'today': [], 'unique_ips': set()}
    
    # Get visitor IP
    visitor_ip = request.environ.get('HTTP_X_FORWARDED_FOR', request.environ.get('REMOTE_ADDR', 'unknown'))
    today = datetime.now().strftime('%Y-%m-%d')
    
    # Track total visits
    data['visitors']['total'] = data['visitors'].get('total', 0) + 1
    
    # Track today's visits
    if 'today' not in data['visitors']:
        data['visitors']['today'] = []
    
    # Clean old daily records (keep only today)
    data['visitors']['today'] = [visit for visit in data['visitors']['today'] if visit.get('date') == today]
    
    # Add today's visit
    data['visitors']['today'].append({
        'ip': visitor_ip,
        'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'date': today
    })
    
    # Track unique IPs (convert set to list for JSON serialization)
    if 'unique_ips' not in data['visitors']:
        data['visitors']['unique_ips'] = []
    
    if isinstance(data['visitors']['unique_ips'], list):
        unique_ips_set = set(data['visitors']['unique_ips'])
    else:
        unique_ips_set = set()
    
    unique_ips_set.add(visitor_ip)
    data['visitors']['unique_ips'] = list(unique_ips_set)
    
    save_data(data)
    return data['visitors']['total']

def get_visitor_count():
    """Get total visitor count"""
    data = load_data()
    return data.get('visitors', {}).get('total', 0)

def mark_message_as_read(message_id):
    """Mark message as read"""
    data = load_data()
    messages = data.get('messages', [])
    for message in messages:
        if message.get('id') == message_id:
            message['read'] = True
            break
    save_data(data)

@app.context_processor
def inject_unread_messages():
    """Make unread messages count available in all templates"""
    return {
        'get_unread_messages_count': get_unread_messages_count,
        'get_visitor_count': get_visitor_count
    }

@app.route('/')
def index():
    """Main portfolio page"""
    data = load_data()
    
    # Track visitor
    track_visitor()
    
    return render_template('index.html', data=data)

@app.route('/contact', methods=['POST'])
def contact():
    """Handle contact form submission"""
    name = request.form.get('name', '').strip()
    email = request.form.get('email', '').strip()
    message = request.form.get('message', '').strip()
    
    if name and email and message:
        try:
            save_message(name, email, message)
            flash('Thank you for your message! I will get back to you soon.', 'success')
        except Exception as e:
            flash('Sorry, there was an error sending your message. Please try again.', 'error')
    else:
        flash('Please fill in all required fields.', 'error')
    
    return redirect(url_for('index') + '#contact')

@app.route('/project/<int:project_id>')
def project_detail(project_id):
    """Project detail page"""
    data = load_data()
    project = None
    
    for p in data.get('projects', []):
        if p.get('id') == project_id:
            project = p
            break
    
    if not project:
        return render_template('404.html'), 404
    
    return render_template('project_detail.html', project=project, data=data)

@app.route('/dashboard/login', methods=['GET', 'POST'])
def dashboard_login():
    """Admin login page"""
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        if (username == ADMIN_CREDENTIALS['username'] and 
            password and 
            check_password_hash(ADMIN_CREDENTIALS['password_hash'], password)):
            session['admin_logged_in'] = True
            flash('Login successful', 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid username or password', 'error')
    
    return render_template('dashboard/login.html')

@app.route('/dashboard/logout')
def dashboard_logout():
    """Admin logout"""
    session.pop('admin_logged_in', None)
    session.pop('admin_id', None)
    flash('Logout successful', 'success')
    return redirect(url_for('dashboard_login'))

@app.route('/dashboard')
def dashboard():
    """Main dashboard page"""
    if not is_logged_in():
        return redirect(url_for('dashboard_login'))
    
    data = load_data()
    unread_count = get_unread_messages_count()
    return render_template('dashboard/index.html', data=data, unread_messages=unread_count)

@app.route('/dashboard/general', methods=['GET', 'POST'])
def dashboard_general():
    """Edit general information"""
    if not is_logged_in():
        return redirect(url_for('dashboard_login'))
    
    data = load_data()
    
    if request.method == 'POST':
        data['name'] = request.form.get('name', '')
        data['title'] = request.form.get('title', '')
        data['description'] = request.form.get('description', '')
        
        # Handle photo upload
        if 'photo' in request.files:
            file = request.files['photo']
            if file and file.filename and allowed_file(file.filename):
                filename = secure_filename(file.filename)
                filename = f"profile_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{filename}"
                file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
                data['photo'] = f"static/assets/uploads/{filename}"
        
        save_data(data)
        flash('General information saved successfully', 'success')
        return redirect(url_for('dashboard_general'))
    
    return render_template('dashboard/general.html', data=data)

@app.route('/dashboard/about', methods=['GET', 'POST'])
def dashboard_about():
    """Edit about section"""
    if not is_logged_in():
        return redirect(url_for('dashboard_login'))
    
    data = load_data()
    
    if request.method == 'POST':
        data['about'] = request.form.get('about', '')
        save_data(data)
        flash('About section saved successfully', 'success')
        return redirect(url_for('dashboard_about'))
    
    return render_template('dashboard/about.html', data=data)

@app.route('/dashboard/skills', methods=['GET', 'POST'])
def dashboard_skills():
    """Edit skills section"""
    if not is_logged_in():
        return redirect(url_for('dashboard_login'))
    
    data = load_data()
    
    if request.method == 'POST':
        skills = []
        skill_names = request.form.getlist('skill_name[]')
        skill_levels = request.form.getlist('skill_level[]')
        
        for name, level in zip(skill_names, skill_levels):
            if name.strip():
                skills.append({
                    'name': name.strip(),
                    'level': int(level) if level.isdigit() else 0
                })
        
        data['skills'] = skills
        save_data(data)
        flash('Skills saved successfully', 'success')
        return redirect(url_for('dashboard_skills'))
    
    return render_template('dashboard/skills.html', data=data)

@app.route('/dashboard/projects')
def dashboard_projects():
    """List all projects"""
    if not is_logged_in():
        return redirect(url_for('dashboard_login'))
    
    data = load_data()
    return render_template('dashboard/projects.html', data=data)

@app.route('/dashboard/projects/add', methods=['GET', 'POST'])
def dashboard_add_project():
    """Add new project"""
    if not is_logged_in():
        return redirect(url_for('dashboard_login'))
    
    if request.method == 'POST':
        data = load_data()
        
        # Generate new project ID
        project_ids = [p.get('id', 0) for p in data.get('projects', [])]
        new_id = max(project_ids) + 1 if project_ids else 1
        
        # Handle image upload
        image_path = "static/assets/project-placeholder.svg"
        if 'image' in request.files:
            file = request.files['image']
            if file and file.filename and allowed_file(file.filename):
                filename = secure_filename(file.filename)
                filename = f"project_{new_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{filename}"
                file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
                image_path = f"static/assets/uploads/{filename}"
        
        # Get technologies
        technologies = []
        tech_list = request.form.getlist('technologies[]')
        for tech in tech_list:
            if tech.strip():
                technologies.append(tech.strip())
        
        new_project = {
            'id': new_id,
            'title': request.form.get('title', ''),
            'description': request.form.get('description', ''),
            'image': image_path,
            'demo_url': request.form.get('demo_url', '#'),
            'github_url': request.form.get('github_url', '#'),
            'technologies': technologies
        }
        
        if 'projects' not in data:
            data['projects'] = []
        data['projects'].append(new_project)
        
        save_data(data)
        flash('Project added successfully', 'success')
        return redirect(url_for('dashboard_projects'))
    
    return render_template('dashboard/add_project.html')

@app.route('/dashboard/projects/edit/<int:project_id>', methods=['GET', 'POST'])
def dashboard_edit_project(project_id):
    """Edit existing project"""
    if not is_logged_in():
        return redirect(url_for('dashboard_login'))
    
    data = load_data()
    project = None
    
    for p in data.get('projects', []):
        if p.get('id') == project_id:
            project = p
            break
    
    if not project:
        flash('Project not found', 'error')
        return redirect(url_for('dashboard_projects'))
    
    if request.method == 'POST':
        project['title'] = request.form.get('title', '')
        project['description'] = request.form.get('description', '')
        project['demo_url'] = request.form.get('demo_url', '#')
        project['github_url'] = request.form.get('github_url', '#')
        
        # Handle image upload
        if 'image' in request.files:
            file = request.files['image']
            if file and file.filename and allowed_file(file.filename):
                filename = secure_filename(file.filename)
                filename = f"project_{project_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{filename}"
                file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
                project['image'] = f"static/assets/uploads/{filename}"
        
        # Get technologies
        technologies = []
        tech_list = request.form.getlist('technologies[]')
        for tech in tech_list:
            if tech.strip():
                technologies.append(tech.strip())
        project['technologies'] = technologies
        
        save_data(data)
        flash('Project updated successfully', 'success')
        return redirect(url_for('dashboard_projects'))
    
    return render_template('dashboard/edit_project.html', project=project)

@app.route('/dashboard/projects/delete/<int:project_id>')
def dashboard_delete_project(project_id):
    """Delete project"""
    if not is_logged_in():
        return redirect(url_for('dashboard_login'))
    
    data = load_data()
    projects = data.get('projects', [])
    
    # Remove project with matching ID
    data['projects'] = [p for p in projects if p.get('id') != project_id]
    
    save_data(data)
    flash('Project deleted successfully', 'success')
    return redirect(url_for('dashboard_projects'))

@app.route('/dashboard/contact', methods=['GET', 'POST'])
def dashboard_contact():
    """Edit contact information"""
    if not is_logged_in():
        return redirect(url_for('dashboard_login'))
    
    data = load_data()
    
    if request.method == 'POST':
        if 'contact' not in data:
            data['contact'] = {}
        
        data['contact']['email'] = request.form.get('email', '')
        data['contact']['phone'] = request.form.get('phone', '')
        data['contact']['location'] = request.form.get('location', '')
        
        save_data(data)
        flash('Contact information saved successfully', 'success')
        return redirect(url_for('dashboard_contact'))
    
    return render_template('dashboard/contact.html', data=data)

@app.route('/dashboard/social', methods=['GET', 'POST'])
def dashboard_social():
    """Edit social media links"""
    if not is_logged_in():
        return redirect(url_for('dashboard_login'))
    
    data = load_data()
    
    if request.method == 'POST':
        if 'social' not in data:
            data['social'] = {}
        
        data['social']['linkedin'] = request.form.get('linkedin', '')
        data['social']['github'] = request.form.get('github', '')
        data['social']['twitter'] = request.form.get('twitter', '')
        data['social']['instagram'] = request.form.get('instagram', '')
        data['social']['facebook'] = request.form.get('facebook', '')
        data['social']['youtube'] = request.form.get('youtube', '')
        data['social']['behance'] = request.form.get('behance', '')
        data['social']['dribbble'] = request.form.get('dribbble', '')
        
        save_data(data)
        flash('Social media links saved successfully', 'success')
        return redirect(url_for('dashboard_social'))
    
    return render_template('dashboard/social.html', data=data)

@app.route('/dashboard/messages')
def dashboard_messages():
    """List all messages"""
    if not is_logged_in():
        return redirect(url_for('dashboard_login'))
    
    data = load_data()
    messages = data.get('messages', [])
    # Sort by date (newest first)
    messages.sort(key=lambda x: x.get('date', ''), reverse=True)
    
    return render_template('dashboard/messages.html', messages=messages)

@app.route('/dashboard/messages/view/<int:message_id>')
def dashboard_view_message(message_id):
    """View specific message"""
    if not is_logged_in():
        return redirect(url_for('dashboard_login'))
    
    data = load_data()
    messages = data.get('messages', [])
    message = None
    
    for m in messages:
        if m.get('id') == message_id:
            message = m
            break
    
    if not message:
        flash('Message not found', 'error')
        return redirect(url_for('dashboard_messages'))
    
    # Mark as read
    if not message.get('read', False):
        mark_message_as_read(message_id)
    
    return render_template('dashboard/view_message.html', message=message)

@app.route('/dashboard/messages/delete/<int:message_id>')
def dashboard_delete_message(message_id):
    """Delete message"""
    if not is_logged_in():
        return redirect(url_for('dashboard_login'))
    
    data = load_data()
    messages = data.get('messages', [])
    
    # Remove message with matching ID
    data['messages'] = [m for m in messages if m.get('id') != message_id]
    
    save_data(data)
    flash('Message deleted successfully', 'success')
    return redirect(url_for('dashboard_messages'))

@app.route('/dashboard/change-password', methods=['GET', 'POST'])
def dashboard_change_password():
    """Change admin password"""
    if not is_logged_in():
        return redirect(url_for('dashboard_login'))
    
    if request.method == 'POST':
        current_password = request.form.get('current_password')
        new_password = request.form.get('new_password')
        confirm_password = request.form.get('confirm_password')
        
        if not current_password or not check_password_hash(ADMIN_CREDENTIALS['password_hash'], current_password):
            flash('Current password is incorrect', 'error')
        elif new_password != confirm_password:
            flash('New password and confirmation do not match', 'error')
        elif not new_password or len(new_password) < 6:
            flash('New password must be at least 6 characters long', 'error')
        else:
            save_admin_password(new_password)
            flash('Password changed successfully', 'success')
            return redirect(url_for('dashboard'))
    
    return render_template('dashboard/change_password.html')

@app.route('/cv-preview')
def cv_preview():
    """CV preview page"""
    data = load_data()
    return render_template('cv_preview.html', data=data)

@app.route('/download-cv')
def download_cv():
    """Download CV as PDF"""
    try:
        import weasyprint
        from flask import make_response
        import io
        
        data = load_data()
        
        # Render HTML template
        html_content = render_template('cv_preview.html', data=data)
        
        # Generate PDF
        pdf_buffer = io.BytesIO()
        weasyprint.HTML(string=html_content, base_url=request.url_root).write_pdf(pdf_buffer)
        pdf_buffer.seek(0)
        
        # Create response
        response = make_response(pdf_buffer.getvalue())
        response.headers['Content-Type'] = 'application/pdf'
        response.headers['Content-Disposition'] = f'attachment; filename="{data.get("name", "CV")}_CV.pdf"'
        
        return response
        
    except ImportError:
        flash('PDF generation library not available. Please install weasyprint.', 'error')
        return redirect(url_for('cv_preview'))
    except Exception as e:
        flash(f'Error generating PDF: {str(e)}', 'error')
        return redirect(url_for('cv_preview'))

@app.route('/documentation.html')
def documentation():
    """Documentation page"""
    with open('documentation.html', 'r', encoding='utf-8') as f:
        content = f.read()
    return content

@app.errorhandler(404)
def page_not_found(e):
    """Custom 404 error page"""
    return render_template('404.html'), 404

if __name__ == '__main__':
    # For production deployment, debug should be False
    debug_mode = os.environ.get('FLASK_DEBUG', 'False').lower() == 'true'
    app.run(host='0.0.0.0', port=5000, debug=debug_mode)
