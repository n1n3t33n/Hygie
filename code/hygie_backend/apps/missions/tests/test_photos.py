"""Préparation des photos de mission : redressement EXIF, réduction et conversion en JPEG."""
import io

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase
from PIL import Image

from apps.missions.services.photos import COTE_MAX_PX, MESSAGE_IMAGE_INVALIDE, preparer_photo
from apps.reservations.services.exceptions import ErreurMetier

ORIENTATION_EXIF = 0x0112
ROTATION_90_HORAIRE = 6  # l'appareil était tourné : l'image doit être pivotée à l'affichage


def _fichier(image, nom, format_image, **options):
    tampon = io.BytesIO()
    image.save(tampon, format=format_image, **options)
    return SimpleUploadedFile(nom, tampon.getvalue(), content_type=f'image/{format_image.lower()}')


def _ouvrir(contenu):
    return Image.open(io.BytesIO(contenu.read()))


class PreparerPhotoTests(SimpleTestCase):
    def test_grande_photo_reduite_en_jpeg_en_gardant_les_proportions(self):
        photo = _fichier(Image.new('RGB', (4000, 3000), (10, 120, 200)), 'voiture.png', 'PNG')

        resultat = _ouvrir(preparer_photo(photo, 'photo_avant'))

        self.assertEqual(resultat.format, 'JPEG')
        self.assertEqual(resultat.size, (COTE_MAX_PX, 1200))

    def test_petite_photo_jamais_agrandie_et_nommee_en_jpg(self):
        photo = _fichier(Image.new('RGB', (640, 480)), 'capot.png', 'PNG')

        preparee = preparer_photo(photo, 'photo_avant')

        self.assertEqual(preparee.name, 'capot.jpg')
        self.assertEqual(_ouvrir(preparee).size, (640, 480))

    def test_orientation_exif_appliquee(self):
        image = Image.new('RGB', (300, 100))
        exif = image.getexif()
        exif[ORIENTATION_EXIF] = ROTATION_90_HORAIRE
        photo = _fichier(image, 'portrait.jpg', 'JPEG', exif=exif)

        resultat = _ouvrir(preparer_photo(photo, 'photo_apres'))

        self.assertEqual(resultat.size, (100, 300))
        self.assertNotIn(ORIENTATION_EXIF, resultat.getexif())

    def test_transparence_remplacee_par_un_fond_blanc(self):
        photo = _fichier(Image.new('RGBA', (20, 20), (0, 0, 0, 0)), 'detour.png', 'PNG')

        resultat = _ouvrir(preparer_photo(photo, 'photo_avant'))

        self.assertEqual(resultat.mode, 'RGB')
        rouge, vert, bleu = resultat.getpixel((10, 10))
        self.assertGreater(min(rouge, vert, bleu), 245)

    def test_fichier_qui_n_est_pas_une_image_refuse_sur_son_champ(self):
        faux = SimpleUploadedFile('note.png', b'pas une image', content_type='image/png')

        with self.assertRaises(ErreurMetier) as contexte:
            preparer_photo(faux, 'photo_apres')

        self.assertEqual(contexte.exception.champ, 'photo_apres')
        self.assertEqual(str(contexte.exception), MESSAGE_IMAGE_INVALIDE)

    def test_fichier_recu_non_modifie(self):
        photo = _fichier(Image.new('RGB', (3000, 3000)), 'origine.png', 'PNG')
        taille_avant = photo.size

        preparer_photo(photo, 'photo_avant')

        self.assertEqual(photo.size, taille_avant)
        photo.seek(0)
        self.assertEqual(Image.open(photo).size, (3000, 3000))
