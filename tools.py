from config import WORKSPACE

FILES = ('index.html', 'style.css', 'script.js')

def get_path(filename):
    if filename not in FILES:
        raise ValueError('File not allowed')
    path = WORKSPACE / filename
    if path.is_symlink() or path.resolve().parent != WORKSPACE.resolve():
        raise ValueError('Unsafe path')
    return path

def read_file(filename):
    path = get_path(filename)
    return path.read_text(encoding='utf-8') if path.exists() else ''

def write_file(filename, content):
    if not isinstance(content, str) or not content.strip():
        raise ValueError('Empty or invalid content')
    get_path(filename).write_text(content, encoding='utf-8')
    print(f'[SAVED] {filename}', flush=True)

def validate_website():
    missing = [f for f in FILES if not read_file(f).strip()]
    if missing:
        return 'Missing or empty: ' + ', '.join(missing)
    return 'All three files exist and are nonempty. Browser tests not run.'
