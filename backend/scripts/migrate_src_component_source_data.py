from sqlalchemy import inspect, text
from app.database import engine

def migrate():
    inspector = inspect(engine)
    if 'student_course_components' not in inspector.get_table_names():
        raise RuntimeError('student_course_components table does not exist; start the application once first.')
    columns = {c['name'] for c in inspector.get_columns('student_course_components')}
    if 'source_data' not in columns:
        with engine.begin() as connection:
            connection.execute(text('ALTER TABLE student_course_components ADD COLUMN source_data TEXT'))
    print('Migration complete: source_data column is available.')

if __name__ == '__main__':
    migrate()
