"""Management command that fills the database with fictional demo data.

Used for the online demo, whose database is rebuilt on every start, and
optionally for local testing. The command is idempotent.
"""

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand, CommandError

from offers_app.models import Offer, OfferDetail
from orders_app.models import Order
from profile_app.models import UserProfile
from reviews_app.models import Review

DEMO_PASSWORD = "coderr-demo-2026"

BUSINESSES = [
    ("sarah_design", "Sarah", "Klein", "Hamburg", "040 1234567",
     "Grafikdesign mit Fokus auf Branding und Logos fuer Startups.",
     "Mo-Fr 9-17"),
    ("tom_webdev", "Tom", "Becker", "Berlin", "030 7654321",
     "Fullstack-Entwickler fuer Websites und Webshops.", "Mo-Fr 10-18"),
    ("lisa_marketing", "Lisa", "Wolf", "Muenchen", "089 2223334",
     "Social-Media-Marketing und Content-Strategie.", "Di-Sa 9-16"),
    ("max_video", "Max", "Hoffmann", "Koeln", "0221 445566",
     "Videoschnitt, Imagefilme und Motion Graphics.", "Mo-Do 8-16"),
]

CUSTOMERS = [
    ("julia_m", "Julia", "Meier", "Leipzig"),
    ("felix_s", "Felix", "Schulz", "Dresden"),
    ("nina_k", "Nina", "Koch", "Bremen"),
    ("paul_r", "Paul", "Richter", "Hannover"),
]

# (business, title, description, [(price, days, revisions, features)] x3)
OFFERS = [
    ("sarah_design", "Logo-Design", "Individuelles Logo inkl. Dateien "
     "fuer Web und Druck.", [
         (90, 4, 2, ["1 Entwurf", "PNG und SVG"]),
         (180, 6, 4, ["3 Entwuerfe", "PNG, SVG, PDF", "Farbvarianten"]),
         (350, 8, -1, ["5 Entwuerfe", "Alle Formate", "Styleguide"])]),
    ("sarah_design", "Visitenkarten-Design", "Druckfertige Visitenkarten "
     "passend zu deinem Branding.", [
         (40, 2, 1, ["Vorderseite"]),
         (70, 3, 2, ["Vorder- und Rueckseite"]),
         (120, 4, 5, ["Beidseitig", "Druckvorbereitung", "QR-Code"])]),
    ("tom_webdev", "Landingpage", "Responsive Landingpage mit "
     "Kontaktformular.", [
         (300, 5, 1, ["1 Seite", "Responsive"]),
         (600, 8, 3, ["1 Seite", "Responsive", "SEO-Basis"]),
         (1100, 12, -1, ["Bis 3 Seiten", "SEO", "Analytics"])]),
    ("tom_webdev", "WordPress-Wartung", "Updates, Backups und "
     "Sicherheits-Checks fuer deine WordPress-Seite.", [
         (50, 1, 0, ["Updates"]),
         (90, 2, 1, ["Updates", "Backup"]),
         (150, 3, 2, ["Updates", "Backup", "Security-Scan"])]),
    ("lisa_marketing", "Instagram-Redaktionsplan", "Monatsplan mit "
     "Posts und Captions fuer Instagram.", [
         (120, 5, 1, ["8 Posts"]),
         (220, 7, 2, ["16 Posts", "Hashtag-Recherche"]),
         (400, 10, 3, ["30 Posts", "Hashtags", "Story-Ideen"])]),
    ("max_video", "Imagefilm-Schnitt", "Professioneller Schnitt deines "
     "Rohmaterials zu einem Imagefilm.", [
         (250, 5, 1, ["Bis 1 Minute"]),
         (480, 8, 2, ["Bis 3 Minuten", "Musik"]),
         (900, 14, 4, ["Bis 5 Minuten", "Musik", "Color Grading"])]),
    ("max_video", "Reels und Shorts", "Kurzvideos fuer Social Media "
     "aus deinem Material.", [
         (60, 2, 1, ["1 Video"]),
         (150, 4, 2, ["3 Videos", "Untertitel"]),
         (280, 6, 3, ["6 Videos", "Untertitel", "Thumbnails"])]),
    ("kevin", "App-Prototyp", "Klickbarer Prototyp deiner App-Idee.", [
        (200, 4, 1, ["5 Screens"]),
        (450, 7, 2, ["12 Screens", "Klickpfade"]),
        (800, 10, -1, ["Bis 25 Screens", "Klickpfade", "Usability-Check"])]),
    ("kevin", "IT-Sicherheitscheck", "Pruefung deiner Website auf "
     "typische Sicherheitsluecken.", [
         (150, 3, 0, ["Basis-Scan", "Kurzbericht"]),
         (350, 5, 1, ["Erweiterter Scan", "Bericht"]),
         (700, 8, 2, ["Vollpruefung", "Bericht", "Massnahmenplan"])]),
]

# (customer, offer title, offer_type, status)
ORDERS = [
    ("julia_m", "Logo-Design", "standard", "completed"),
    ("felix_s", "Logo-Design", "premium", "in_progress"),
    ("andrey", "Landingpage", "standard", "in_progress"),
    ("nina_k", "Landingpage", "basic", "completed"),
    ("paul_r", "Imagefilm-Schnitt", "premium", "cancelled"),
    ("andrey", "App-Prototyp", "basic", "completed"),
    ("julia_m", "IT-Sicherheitscheck", "standard", "in_progress"),
    ("felix_s", "Reels und Shorts", "standard", "completed"),
    ("nina_k", "Instagram-Redaktionsplan", "premium", "in_progress"),
]

# (customer, business, rating, description)
REVIEWS = [
    ("julia_m", "sarah_design", 5, "Tolles Logo, sehr schnelle Umsetzung."),
    ("felix_s", "sarah_design", 4, "Gute Kommunikation, kleine "
     "Verzoegerung."),
    ("nina_k", "tom_webdev", 5, "Landingpage sieht super aus."),
    ("andrey", "kevin", 4, "Prototyp hat uns beim Pitch sehr geholfen."),
    ("felix_s", "max_video", 5, "Die Reels kommen sehr gut an."),
    ("paul_r", "max_video", 3, "Ergebnis ok, Abstimmung war zaeh."),
]

TYPES = ["basic", "standard", "premium"]


def get_or_create_user(username, profile_type, **user_fields):
    """Return the demo user; create it with profile if missing."""
    user = User.objects.filter(username=username).first()
    if user is None:
        user = User.objects.create_user(
            username=username, email=f"{username}@coderr.test",
            password=DEMO_PASSWORD, **user_fields,
        )
    UserProfile.objects.get_or_create(user=user, defaults={
        "type": profile_type})
    return user


def create_users():
    """Create businesses and customers and fill their profiles."""
    for name, first, last, loc, tel, desc, hours in BUSINESSES:
        user = get_or_create_user(
            name, "business", first_name=first, last_name=last)
        UserProfile.objects.filter(user=user).update(
            location=loc, tel=tel, description=desc, working_hours=hours)
    for name, first, last, loc in CUSTOMERS:
        user = get_or_create_user(
            name, "customer", first_name=first, last_name=last)
        UserProfile.objects.filter(user=user).update(location=loc)


def create_offers():
    """Create every demo offer with its three details once."""
    for username, title, description, tiers in OFFERS:
        user = User.objects.get(username=username)
        offer, created = Offer.objects.get_or_create(
            user=user, title=title, defaults={"description": description})
        if not created:
            continue
        for offer_type, (price, days, revisions, features) in zip(
                TYPES, tiers):
            OfferDetail.objects.create(
                offer=offer, title=f"{title} {offer_type.capitalize()}",
                revisions=revisions, delivery_time_in_days=days,
                price=price, features=features, offer_type=offer_type)


def create_orders():
    """Create the demo orders as copies of offer details once."""
    for customer, offer_title, offer_type, status in ORDERS:
        detail = OfferDetail.objects.select_related("offer__user").get(
            offer__title=offer_title, offer_type=offer_type)
        Order.objects.get_or_create(
            customer_user=User.objects.get(username=customer),
            business_user=detail.offer.user, title=detail.title,
            defaults={
                "revisions": detail.revisions, "price": detail.price,
                "delivery_time_in_days": detail.delivery_time_in_days,
                "features": detail.features, "offer_type": offer_type,
                "status": status})


def create_reviews():
    """Create the demo reviews once per customer and business."""
    for customer, business, rating, description in REVIEWS:
        Review.objects.get_or_create(
            reviewer=User.objects.get(username=customer),
            business_user=User.objects.get(username=business),
            defaults={"rating": rating, "description": description})


class Command(BaseCommand):
    """Create demo businesses, customers, offers, orders and reviews."""

    help = "Fills the database with fictional demo data."

    def handle(self, *args, **options):
        """Create all demo data; the guest users must exist first."""
        guests = User.objects.filter(username__in=["kevin", "andrey"])
        if guests.count() < 2:
            raise CommandError(
                "Run 'python manage.py create_guest_users' first."
            )
        create_users()
        create_offers()
        create_orders()
        create_reviews()
        self.stdout.write(self.style.SUCCESS(
            f"Users: {User.objects.count()}, "
            f"offers: {Offer.objects.count()}, "
            f"orders: {Order.objects.count()}, "
            f"reviews: {Review.objects.count()}"
        ))
