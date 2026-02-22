#!/bin/bash

# Quick start script for PostgreSQL migration
# Run this script to set up PostgreSQL and import data

set -e

echo "🚀 Italian Learner - PostgreSQL Migration Setup"
echo "================================================"

# Step 1: Install PostgreSQL
echo ""
echo "📦 Checking PostgreSQL..."
if command -v psql &> /dev/null; then
    echo "✅ PostgreSQL is already installed"
else
    echo "❌ PostgreSQL not found. Installing..."
    sudo apt-get update
    sudo apt-get install -y postgresql postgresql-contrib
fi

# Step 2: Start PostgreSQL
echo ""
echo "🔄 Starting PostgreSQL service..."
sudo systemctl start postgresql
echo "✅ PostgreSQL service started"

# Step 3: Create database and user
echo ""
echo "🗄️ Creating database and user..."
sudo -u postgres psql <<SQL
DROP DATABASE IF EXISTS italian_learner;
DROP ROLE IF EXISTS postgres;
CREATE USER postgres WITH PASSWORD 'postgres';
CREATE DATABASE italian_learner OWNER postgres;
GRANT ALL PRIVILEGES ON DATABASE italian_learner TO postgres;
SQL
echo "✅ Database and user created"

# Step 4: Install Python dependencies
echo ""
echo "📚 Installing Python dependencies..."
pip install -r requirements.txt
echo "✅ Dependencies installed"

# Step 5: Run migrations
echo ""
echo "🔄 Running Django migrations..."
python manage.py migrate
echo "✅ Migrations completed"

# Step 6: Import data
echo ""
echo "📥 Importing data from files..."
python manage.py import_data
echo "✅ Data imported"

# Step 7: Create superuser
echo ""
echo "👤 Creating Django superuser..."
python manage.py createsuperuser --noinput --username admin --email admin@example.com 2>/dev/null || echo "⚠️  Superuser already exists"

echo ""
echo "✨ Setup complete! You can now run:"
echo "   python manage.py runserver"
echo ""
echo "🌐 Visit:"
echo "   - Main app: http://127.0.0.1:8000"
echo "   - Admin panel: http://127.0.0.1:8000/admin"
echo ""
echo "📚 For detailed instructions, see POSTGRES_MIGRATION.md"
