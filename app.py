import os
import json

from datetime import datetime

from dotenv import load_dotenv
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import exc

load_dotenv()

app = Flask(__name__)
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'default-secret-key-change-me')
app.config['SQLALCHEMY_DATABASE_URI'] = os.getenv('DATABASE_URL')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False


if not app.config['SQLALCHEMY_DATABASE_URI']:
    raise ValueError("DATABASE_URL environment variable is not set!")

db = SQLAlchemy(app)


class Record(db.Model):
    __tablename__ = 'records'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), nullable=False)
    date = db.Column(db.DateTime, nullable=False)

    def __repr__(self):
        return f'<Record {self.name}>'


def validate_date(date_str):
    """Validate date string in format YYYY-MM-DD_HH:mm"""
    try:
        return datetime.strptime(date_str, '%Y-%m-%d_%H:%M')
    except ValueError:
        return None


def validate_record(item):
    """Validate single record"""
    # Check required keys
    if 'name' not in item or 'date' not in item:
        return False, "Missing required key (name or date)"

    name = item.get('name')
    date_str = item.get('date')

    # Validate name
    if not isinstance(name, str):
        return False, "Name must be a string"

    if len(name) >= 50:
        return False, f"Name length must be less than 50 characters (got {len(name)})"

    # Validate date
    validated_date = validate_date(date_str)
    if validated_date is None:
        return False, f"Invalid date format (expected YYYY-MM-DD_HH:mm, got {date_str})"

    return True, (name, validated_date)


@app.route('/')
def index():
    return render_template('upload.html')


@app.route('/upload', methods=['POST'])
def upload_file():
    if 'file' not in request.files:
        flash('No file uploaded', 'error')
        return redirect(url_for('index'))

    file = request.files['file']

    if file.filename == '':
        flash('No file selected', 'error')
        return redirect(url_for('index'))

    if not file.filename.endswith('.json'):
        flash('Only JSON files are allowed', 'error')
        return redirect(url_for('index'))

    try:
        data = json.load(file)
    except json.JSONDecodeError as e:
        flash(f'Invalid JSON format: {str(e)}', 'error')
        return redirect(url_for('index'))

    if not isinstance(data, list):
        flash('JSON root must be an array', 'error')
        return redirect(url_for('index'))

    validated_records = []
    errors = []

    for idx, item in enumerate(data):
        is_valid, result = validate_record(item)
        if is_valid:
            validated_records.append(result)
        else:
            errors.append(f"Record #{idx + 1}: {result}")

    if errors:
        for error in errors:
            flash(error, 'error')
        return redirect(url_for('index'))

    if not validated_records:
        flash('No valid records to import', 'error')
        return redirect(url_for('index'))

    # Save to database
    try:
        for name, date_val in validated_records:
            record = Record(name=name, date=date_val)
            db.session.add(record)
        db.session.commit()
        flash(f'Successfully imported {len(validated_records)} records', 'success')
    except exc.SQLAlchemyError as e:
        db.session.rollback()
        flash(f'Database error: {str(e)}', 'error')

    return redirect(url_for('index'))


@app.route('/view')
def view_records():
    return render_template('view.html')


@app.route('/api/records')
def get_records():
    records = Record.query.all()
    return jsonify([{
        'id': r.id,
        'name': r.name,
        'date': r.date.strftime('%Y-%m-%d_H:%M')
    } for r in records])


if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True, host='0.0.0.0', port=5000)