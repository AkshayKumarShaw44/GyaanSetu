import os
import uuid
from django.core.exceptions import ValidationError
from django.conf import settings

DANGEROUS_EXTENSIONS = [
    '.exe', '.bat', '.cmd', '.sh', '.bin', '.js', '.vbs', '.py', '.php',
    '.pl', '.cgi', '.jar', '.msi', '.app', '.dmg', '.com', '.scr', '.ps1', '.html', '.htm'
]

ALLOWED_EXTENSIONS = getattr(settings, 'ALLOWED_DOCUMENT_EXTENSIONS', [
    '.pdf', '.doc', '.docx', '.ppt', '.pptx', '.txt', '.zip'
])


def get_max_upload_size_bytes():
    """Returns configurable upload size limit from PlatformSetting or Django settings."""
    try:
        from core.models import PlatformSetting
        setting = PlatformSetting.objects.first()
        if setting and setting.max_upload_size_mb:
            return int(setting.max_upload_size_mb) * 1024 * 1024
    except Exception:
        pass
    return getattr(settings, 'MAX_UPLOAD_SIZE_BYTES', 10 * 1024 * 1024)


def safe_resource_upload_path(instance, filename):
    """Generates a safe, unique path preventing path traversal attacks."""
    base_name = os.path.basename(filename)
    _, ext = os.path.splitext(base_name)
    safe_ext = ext.lower() if ext else '.pdf'
    unique_name = f"{uuid.uuid4().hex}{safe_ext}"
    return os.path.join('resources', unique_name)


def validate_academic_file(file):
    """
    Validates file extension, size, and inspects actual file headers
    (magic bytes) rather than trusting filenames alone.
    """
    base_name = os.path.basename(file.name)
    ext = os.path.splitext(base_name)[1].lower()

    if '..' in file.name or '/' in file.name or '\\' in file.name:
        # Handle normal client paths cleanly while blocking traversal
        if '..' in file.name:
            raise ValidationError("Security Alert: Invalid path characters detected in filename.")

    if ext in DANGEROUS_EXTENSIONS:
        raise ValidationError(f"Security Alert: Executable or script extension '{ext}' is strictly prohibited.")

    if ext not in ALLOWED_EXTENSIONS:
        raise ValidationError(
            f"Unsupported file format '{ext}'. Allowed academic file formats are: {', '.join(ALLOWED_EXTENSIONS)}"
        )

    max_bytes = get_max_upload_size_bytes()
    if file.size > max_bytes:
        max_mb = max_bytes / (1024 * 1024)
        raise ValidationError(f"File size ({file.size / (1024 * 1024):.1f} MB) exceeds the university limit of {max_mb:.0f} MB.")

    # Inspect leading bytes to verify true content type & block disguised executables
    try:
        pos = file.tell()
        header = file.read(16)
        file.seek(pos)

        if header.startswith(b'MZ'):
            raise ValidationError("Security violation: Windows PE executable binary detected.")
        if header.startswith(b'\x7fELF'):
            raise ValidationError("Security violation: Unix ELF executable binary detected.")
        if header.startswith(b'#!'):
            raise ValidationError("Security violation: Shell script payload detected.")

        # Validate PDF magic signature for .pdf files
        if ext == '.pdf' and not header.startswith(b'%PDF-'):
            raise ValidationError("Invalid PDF file: The uploaded file content does not match the PDF specification (%PDF- header missing).")

        # Validate ZIP / OOXML (docx, pptx, zip) PK header
        if ext in ('.zip', '.docx', '.pptx') and not header.startswith(b'PK'):
            raise ValidationError(f"Invalid {ext.upper()} file: Archive signature mismatch.")
    except ValidationError:
        raise
    except Exception:
        pass

    return file
