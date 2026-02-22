# PostgreSQL Migration Guide

Dit document beschrijft hoe je de Italian Learner app van SQLite naar PostgreSQL migreert.

## Stap 1: PostgreSQL installeren

```bash
# Ubuntu/Debian
sudo apt-get install postgresql postgresql-contrib

# Start PostgreSQL service
sudo systemctl start postgresql
```

## Stap 2: Database en user aanmaken

```bash
# Log in als postgres user
sudo -u postgres psql

# In de PostgreSQL shell:
CREATE DATABASE italian_learner;
CREATE USER postgres WITH PASSWORD 'postgres';
ALTER ROLE postgres SET client_encoding TO 'utf8';
ALTER ROLE postgres SET default_transaction_isolation TO 'read committed';
ALTER ROLE postgres SET default_transaction_deferrable TO on;
ALTER ROLE postgres SET default_transaction_level TO 'committed';
GRANT ALL PRIVILEGES ON DATABASE italian_learner TO postgres;
\q
```

## Stap 3: Python dependencies installeren

```bash
pip install -r requirements.txt
```

Het bestand is al updated met `psycopg2-binary==2.9.9`

## Stap 4: Django migrations installeren

```bash
python manage.py migrate
```

Dit zal alle database tables aanmaken in PostgreSQL.

## Stap 5: Data importeren

```bash
python manage.py import_data
```

Dit commando importeert:
- Vocabulary pairs uit `vocab_data.txt`
- Reading stories uit `reading_stories.json`
- Grammar exercises uit `grammar_exercises.json`

## Stap 6: Exporteren naar MySQL

When je de data later in je ander project (met MySQL) wilt gebruiken:

```bash
# Dump PostgreSQL data naar SQL format
pg_dump -U postgres -h localhost italian_learner > italian_learner_backup.sql

# Importeer in MySQL
mysql -u root -p jouw_database < italian_learner_backup.sql
```

Of, als je Django models wilt gebruiken:

```bash
# Export data als JSON (voor transfer tussen databases)
python manage.py dumpdata trainer > trainer_data.json

# In je MySQL project:
python manage.py loaddata trainer_data.json
```

## Stap 7: Applicatie testen

```bash
python manage.py runserver
```

Controleer of:
- /admin werkt (optioneel: maak superuser aan)
- Alle vocabulaire is geïmporteerd
- Leesexamens werken
- Grammatica oefeningen beschikbaar zijn

## Notes

- **Database credentials**: Momenteel hardcoded in `settings.py`. Voor production, maak use van environment variables
- **Django Admin**: Add `django.contrib.admin` aan INSTALLED_APPS in settings.py als je het admin panel wilt gebruiken
- **Backup**: Maak altijd een backup voordat je grote veranderingen maakt

```bash
# PostgreSQL backup
pg_dump -U postgres italian_learner > backup_$(date +%Y%m%d).sql
```

## Troubleshooting

**"Could not connect to PostgreSQL"**
- Zet PostgreSQL service aan: `sudo systemctl start postgresql`
- Check credentials in settings.py

**"Database does not exist"**
- Zet de database aan met de commando's uit Stap 2

**"Permission denied"**
- Zet juiste permissions in PostgreSQL:
  ```bash
  sudo -u postgres psql italian_learner
  GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO postgres;
  ```
