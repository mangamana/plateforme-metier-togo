"""
Référentiel initial des métiers (chargé par la migration 0002, idempotent).

Il s'agit d'une BASE DE DÉPART, pas d'une nomenclature officielle : l'administration
complète, renomme ou désactive catégories, métiers, spécialités et compétences depuis
l'interface d'administration, sans modifier le code. Toute évolution ultérieure de ce
fichier doit faire l'objet d'une nouvelle migration de données.

Format : (catégorie, icône Lucide, [(métier, [spécialités], [compétences])])
"""

CATEGORIES = [
    (
        "Artisanat et textile",
        "scissors",
        [
            (
                "Couturier / Couturière",
                ["Couture homme", "Couture femme", "Tenues traditionnelles", "Retouches"],
                ["Prise de mesures", "Coupe et patronage", "Couture à la machine", "Finitions et retouches"],
            ),
            ("Tailleur", ["Costumes", "Tenues de cérémonie"], ["Prise de mesures", "Coupe et patronage"]),
            ("Tisserand / Tisserande", ["Pagne tissé (kente)"], ["Tissage traditionnel"]),
            ("Brodeur / Brodeuse", ["Broderie main", "Broderie machine"], ["Broderie"]),
            ("Artisan d'accessoires", ["Perles", "Maroquinerie", "Bijoux"], ["Création d'accessoires"]),
        ],
    ),
    (
        "Beauté et bien-être",
        "sparkles",
        [
            (
                "Coiffeur / Coiffeuse",
                ["Tresses", "Coiffure afro", "Barbier", "Tissage et perruques"],
                ["Tressage", "Coupe de cheveux", "Soins capillaires"],
            ),
            ("Maquilleur / Maquilleuse", ["Maquillage de mariage", "Maquillage événementiel"], ["Maquillage"]),
            ("Esthéticien / Esthéticienne", ["Soins du visage", "Épilation"], ["Soins esthétiques"]),
            ("Prothésiste ongulaire", ["Pose de faux ongles", "Manucure", "Pédicure"], ["Pose d'ongles"]),
        ],
    ),
    (
        "Agriculture",
        "sprout",
        [
            (
                "Agriculteur / Agricultrice",
                ["Cultures vivrières", "Cultures de rente"],
                ["Préparation des sols", "Semis et plantation", "Récolte"],
            ),
            ("Maraîcher / Maraîchère", ["Légumes", "Cultures sous irrigation"], ["Maraîchage", "Irrigation"]),
        ],
    ),
    (
        "Élevage et pêche",
        "fish",
        [
            (
                "Éleveur / Éleveuse",
                ["Bovins", "Petits ruminants", "Porcins"],
                ["Alimentation animale", "Soins aux animaux"],
            ),
            ("Aviculteur / Avicultrice", ["Poulets de chair", "Poules pondeuses"], ["Aviculture"]),
            ("Pisciculteur / Piscicultrice", ["Tilapia", "Silure"], ["Pisciculture"]),
        ],
    ),
    (
        "Bâtiment et travaux publics",
        "hard-hat",
        [
            ("Maçon", ["Gros œuvre", "Fondations", "Crépissage"], ["Maçonnerie", "Lecture de plan", "Dosage du béton"]),
            ("Carreleur", ["Sols", "Murs", "Salles de bain"], ["Pose de carrelage"]),
            (
                "Peintre en bâtiment",
                ["Intérieur", "Façades", "Peinture décorative"],
                ["Peinture", "Préparation des surfaces"],
            ),
            ("Chef de chantier", [], ["Lecture de plan", "Organisation de chantier", "Encadrement d'équipe"]),
            ("Architecte", [], ["Conception architecturale", "Lecture de plan", "Dessin assisté par ordinateur"]),
        ],
    ),
    (
        "Bois et menuiserie",
        "hammer",
        [
            (
                "Menuisier",
                ["Menuiserie bois", "Menuiserie aluminium", "Portes et fenêtres"],
                ["Travail du bois", "Lecture de plan"],
            ),
            (
                "Ébéniste",
                ["Meubles sur mesure", "Restauration de meubles"],
                ["Travail du bois", "Finitions et vernissage"],
            ),
            ("Charpentier", ["Charpente bois", "Toitures"], ["Charpente", "Travail du bois"]),
        ],
    ),
    (
        "Métallurgie et soudure",
        "flame",
        [
            (
                "Soudeur",
                ["Soudure à l'arc", "Soudure inox", "Soudure aluminium"],
                ["Soudure à l'arc", "Lecture de plan"],
            ),
            ("Ferronnier", ["Portails", "Grilles et garde-corps"], ["Ferronnerie", "Soudure à l'arc"]),
        ],
    ),
    (
        "Électricité et électronique",
        "zap",
        [
            (
                "Électricien bâtiment",
                ["Installation domestique", "Installation industrielle"],
                ["Installation électrique domestique", "Lecture de schémas électriques", "Dépannage électrique"],
            ),
            ("Installateur solaire", ["Kits solaires", "Pompage solaire"], ["Installation de panneaux solaires"]),
            ("Électronicien", [], ["Réparation de cartes électroniques"]),
        ],
    ),
    (
        "Plomberie et installations",
        "droplets",
        [
            ("Plombier", ["Sanitaire", "Adduction d'eau"], ["Plomberie sanitaire", "Recherche de fuites"]),
            (
                "Frigoriste",
                ["Climatisation", "Chambres froides"],
                ["Installation de climatiseurs", "Maintenance frigorifique"],
            ),
        ],
    ),
    (
        "Réparation et maintenance",
        "wrench",
        [
            (
                "Mécanicien automobile",
                ["Véhicules légers", "Poids lourds", "Motos"],
                ["Diagnostic de panne", "Entretien de véhicules"],
            ),
            ("Électricien automobile", [], ["Électricité automobile", "Diagnostic de panne"]),
            ("Réparateur de téléphones", ["Smartphones", "Remplacement d'écrans"], ["Réparation de téléphones"]),
            (
                "Technicien informatique",
                ["Maintenance de PC", "Installation de logiciels"],
                ["Maintenance informatique"],
            ),
            ("Réparateur électroménager", ["Réfrigérateurs", "Machines à laver"], ["Réparation d'électroménager"]),
        ],
    ),
    (
        "Alimentation et restauration",
        "chef-hat",
        [
            (
                "Cuisinier / Cuisinière",
                ["Cuisine togolaise", "Cuisine internationale"],
                ["Cuisine", "Hygiène alimentaire"],
            ),
            (
                "Pâtissier / Pâtissière",
                ["Gâteaux de cérémonie", "Viennoiseries"],
                ["Pâtisserie", "Hygiène alimentaire"],
            ),
            ("Boulanger / Boulangère", [], ["Boulangerie", "Hygiène alimentaire"]),
            ("Traiteur", ["Mariages", "Événements d'entreprise"], ["Cuisine", "Organisation d'événements"]),
            (
                "Transformateur agroalimentaire",
                ["Gari", "Huile de palme", "Jus de fruits"],
                ["Transformation agroalimentaire", "Hygiène alimentaire"],
            ),
        ],
    ),
    (
        "Transport et logistique",
        "truck",
        [
            ("Chauffeur", ["Véhicule léger", "Poids lourd"], ["Conduite", "Sécurité routière"]),
            ("Conducteur de taxi-moto", [], ["Conduite", "Sécurité routière"]),
            ("Livreur / Livreuse", [], ["Livraison"]),
        ],
    ),
    (
        "Services à la personne",
        "hand-heart",
        [
            ("Aide à domicile", [], ["Entretien du domicile"]),
            ("Garde d'enfants", [], ["Garde d'enfants"]),
        ],
    ),
    (
        "Services numériques et informatiques",
        "laptop",
        [
            (
                "Développeur web",
                ["Front-end", "Back-end", "Sites vitrines"],
                ["HTML et CSS", "JavaScript", "Python", "PHP"],
            ),
            ("Développeur mobile", ["Android", "iOS", "Multiplateforme"], ["Développement Android", "Flutter"]),
            ("Data analyst", [], ["Analyse de données", "Excel avancé", "SQL"]),
            ("Data scientist", [], ["Apprentissage automatique", "Python", "Analyse de données"]),
            ("Graphiste", ["Identité visuelle", "Supports imprimés"], ["Conception graphique", "Retouche photo"]),
            ("Technicien réseau", [], ["Installation de réseaux", "Configuration de routeurs"]),
            ("Spécialiste en cybersécurité", [], ["Sécurité des systèmes d'information", "Tests d'intrusion"]),
        ],
    ),
    (
        "Commerce et distribution",
        "store",
        [
            ("Commerçant / Commerçante", [], ["Vente", "Gestion de stock"]),
        ],
    ),
    (
        "Enseignement et formation",
        "graduation-cap",
        [
            ("Formateur professionnel / Formatrice professionnelle", [], ["Pédagogie", "Animation de formation"]),
            ("Répétiteur / Répétitrice", [], ["Soutien scolaire"]),
        ],
    ),
    (
        "Communication et création",
        "palette",
        [
            ("Photographe", ["Mariages", "Portraits", "Produits"], ["Photographie", "Retouche photo"]),
            ("Vidéaste", ["Événements", "Publicité"], ["Tournage vidéo", "Montage vidéo"]),
        ],
    ),
    ("Autres métiers", "briefcase", []),
]
