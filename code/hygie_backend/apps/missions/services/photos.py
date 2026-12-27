"""
Préparation des photos de mission avant enregistrement (décision du 24/12/2026 : photos
réduites à l'envoi, pour économiser l'espace de stockage et accélérer l'affichage mobile).

La photo reçue (10 Mo au plus, RG2) est redressée selon son orientation EXIF, ramenée à
COTE_MAX_PX de côté au plus et réenregistrée en JPEG. Le fichier reçu n'est pas modifié :
une copie est renvoyée.
"""
from io import BytesIO
from pathlib import Path

from django.core.files.base import ContentFile
from django.utils.translation import gettext_lazy
from PIL import Image, ImageOps, UnidentifiedImageError

from apps.reservations.services.exceptions import ErreurMetier

COTE_MAX_PX = 1600
QUALITE_JPEG = 82
FOND_TRANSPARENCE = (255, 255, 255)  # le JPEG n'a pas de transparence : fond blanc
MESSAGE_IMAGE_INVALIDE = gettext_lazy("Le fichier envoyé n'est pas une image valide.")


def _en_rvb(image):
    """Copie RVB de l'image ; les zones transparentes deviennent blanches."""
    if image.mode in ('RGBA', 'LA') or 'transparency' in image.info:
        avec_alpha = image.convert('RGBA')
        fond = Image.new('RGB', avec_alpha.size, FOND_TRANSPARENCE)
        fond.paste(avec_alpha, mask=avec_alpha.getchannel('A'))
        return fond
    return image.convert('RGB')


def _nom_jpeg(photo):
    return f"{Path(photo.name or 'photo').stem or 'photo'}.jpg"


def preparer_photo(photo, champ):
    """Renvoie une copie JPEG redressée et réduite de la photo ; ErreurMetier sur `champ` sinon."""
    try:
        photo.seek(0)
        with Image.open(photo) as image:
            redressee = ImageOps.exif_transpose(image)
            rvb = _en_rvb(redressee)
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError) as erreur:
        raise ErreurMetier(MESSAGE_IMAGE_INVALIDE, champ=champ) from erreur
    rvb.thumbnail((COTE_MAX_PX, COTE_MAX_PX))
    tampon = BytesIO()
    rvb.save(tampon, format='JPEG', quality=QUALITE_JPEG, optimize=True)
    return ContentFile(tampon.getvalue(), name=_nom_jpeg(photo))
