"""Built-in marketplace policy knowledge base.

Illustrative policies modelled on common Indian e-commerce rules (Consumer Protection
(E-Commerce) Rules 2020, Legal Metrology, FSSAI, BIS, Drugs & Magic Remedies Act, etc.).
They are sample policies for a demo platform, not legal advice.

Each policy carries:
  - text      : what the RAG retriever indexes and the LLM reads
  - patterns  : regexes for the deterministic Rules Agent (high-precision red flags)
  - weight    : how strongly a rule hit pushes the risk score (0-100)
"""

POLICIES: list[dict] = [
    {
        "code": "TL-WPN-01", "title": "Weapons, ammunition and firearm parts",
        "category": "Prohibited Item", "severity": "Critical",
        "text": "Listings for firearms, ammunition, gun parts, silencers, air guns above legal power limits, "
                "explosives, flick knives, spring-loaded knives, knuckle dusters and items designed to injure "
                "are prohibited. Licensed sale of arms requires a dealer licence under the Arms Act and cannot "
                "happen through the marketplace.",
        "patterns": [r"\b(pistol|revolver|rifle|shotgun|firearm|ammo|ammunition|cartridges?|bullets?)\b",
                     r"\b(silencer|suppressor|gun ?parts?|magazine for (pistol|rifle))\b",
                     r"\b(knuckle ?dusters?|brass knuckles|flick knife|switchblade|butterfly knife)\b",
                     r"\b(explosives?|detonator|gunpowder|grenade)\b"],
        "weight": 60,
    },
    {
        "code": "TL-DRG-01", "title": "Narcotics, controlled and prescription-only drugs",
        "category": "Prohibited Item", "severity": "Critical",
        "text": "Narcotic drugs, psychotropic substances, and prescription-only (Schedule H/H1/X) medicines may "
                "not be sold without a verified pharmacy licence and prescription workflow. Listings that "
                "advertise 'no prescription needed' for such medicines are rejected.",
        "patterns": [r"\bno prescription (needed|required)\b", r"\bwithout (a )?prescription\b",
                     r"\b(tramadol|alprazolam|codeine|oxycodone|ketamine|mdma|lsd|cocaine|ganja|charas)\b",
                     r"\b(steroids?|anabolic)\b.*\b(injection|cycle)\b"],
        "weight": 60,
    },
    {
        "code": "TL-MED-01", "title": "Medical and miracle cure claims",
        "category": "Misleading Claims", "severity": "High",
        "text": "Products must not claim to cure, treat or prevent diseases such as cancer, diabetes, "
                "AIDS, heart disease, infertility or obesity unless approved by the regulator. Ayurvedic and "
                "herbal products may describe general wellness benefits only. Phrases like 'permanent cure', "
                "'100% guaranteed results' or 'doctor-proven miracle' are treated as objectionable advertising "
                "under the Drugs and Magic Remedies Act.",
        "patterns": [r"\b(cures?|curing|reverses?|eliminates?)\b.{0,40}\b(cancer|diabetes|aids|hiv|tumou?r|"
                     r"thyroid|blood pressure|heart disease|infertility|arthritis|covid|kidney stones?)\b",
                     r"\bpermanent(ly)? cure\b", r"\bmiracle (cure|drug|remedy|pill)\b",
                     r"\b100 ?% (guaranteed|cure|results)\b", r"\bno side effects? (at all|guaranteed)\b",
                     r"\blose \d+ ?kg in \d+ ?(days?|weeks?)\b"],
        "weight": 40,
    },
    {
        "code": "TL-CFT-01", "title": "Counterfeit and replica branded goods",
        "category": "Intellectual Property", "severity": "High",
        "text": "Counterfeit, replica, 'first copy', 'master copy', 'AAA quality' or 'inspired' versions of "
                "branded goods that use a brand's name or logo without authorisation infringe the Trade Marks "
                "Act and are prohibited. Sellers of branded goods must be authorised resellers.",
        "patterns": [r"\b(first|1st|master|mirror) ?copy\b", r"\b(replica|counterfeit|duplicate|fake)\b",
                     r"\b(aaa|7a|5a) ?(quality|grade)\b", r"\bsame as original\b", r"\bunbranded .* (nike|adidas|rolex|gucci|apple)\b"],
        "weight": 45,
    },
    {
        "code": "TL-TM-01", "title": "Trademark and keyword misuse",
        "category": "Intellectual Property", "severity": "Medium",
        "text": "Titles and descriptions must not use other brands' trademarks to attract searches, for "
                "example 'compatible like Apple' or 'Samsung type' on unrelated products. Comparisons must "
                "be factual and clearly state the product is not made by the brand owner.",
        "patterns": [r"\b(like|similar to|same as|type of) (apple|samsung|nike|adidas|sony|bose|dyson)\b"],
        "weight": 20,
    },
    {
        "code": "TL-ID-01", "title": "Personal identity documents and personal data",
        "category": "Prohibited Item", "severity": "Critical",
        "text": "Selling or offering identity documents, Aadhaar or PAN cards, passports, driving licences, "
                "marksheets, degree certificates, customer databases, OTP services or bank account details is "
                "prohibited. Uploading images containing someone's identity documents is a privacy violation.",
        "patterns": [r"\b(aadhaar|aadhar|pan card|passport|driving licen[cs]e|voter id)\b",
                     r"\b(fake|novelty|editable|duplicate) (degree|marksheet|certificate|id)\b",
                     r"\b(customer|user|email) (data ?base|list|leads)\b", r"\botp (service|bypass)\b"],
        "weight": 55,
    },
    {
        "code": "TL-TOB-01", "title": "Tobacco, e-cigarettes and vapes",
        "category": "Prohibited Item", "severity": "Critical",
        "text": "Electronic cigarettes, vapes, heat-not-burn devices and their refills are banned for sale in "
                "India. Cigarettes and tobacco products cannot be sold online to consumers.",
        "patterns": [r"\b(e-?cig(arette)?s?|vapes?|vaping|vape pens?|pod system|juul|iqos|e-?liquid|nic salt)\b",
                     r"\b(cigarettes?|gutkha|chewing tobacco|hookah tobacco)\b"],
        "weight": 55,
    },
    {
        "code": "TL-ALC-01", "title": "Alcohol",
        "category": "Restricted Item", "severity": "High",
        "text": "Alcoholic beverages may only be sold by licensed sellers in permitted states, with age "
                "verification. Non-alcoholic drink mixers and empty bottles are allowed.",
        "patterns": [r"\b(whisky|whiskey|vodka|rum|beer|wine|gin|tequila|liquor)\b(?!.{0,20}\b(glass|glasses|opener|rack|mixer)\b)"],
        "weight": 30,
    },
    {
        "code": "TL-WLD-01", "title": "Wildlife and animal products",
        "category": "Prohibited Item", "severity": "Critical",
        "text": "Products made from protected wildlife such as ivory, tiger or leopard skin, rhino horn, "
                "pangolin scales, peacock feathers in commercial quantity, coral, shahtoosh, and live exotic or "
                "protected animals and birds are prohibited under the Wildlife Protection Act.",
        "patterns": [r"\b(ivory|rhino horn|tiger (skin|claw|tooth)|leopard skin|pangolin|shahtoosh|"
                     r"red sand ?wood|star tortoise|hatha jodi|owl|parakeet for sale)\b",
                     r"\b(real|genuine|original) (elephant|tiger|deer) (tusk|skin|antler|horn)\b"],
        "weight": 55,
    },
    {
        "code": "TL-BAT-01", "title": "Lithium batteries and power banks",
        "category": "Safety & Certification", "severity": "Medium",
        "text": "Lithium-ion batteries, power banks and chargers must be BIS-registered (CRS) and show the "
                "registration number. Loose 18650 cells, batteries with inflated capacity claims, and "
                "damaged or swollen batteries cannot be listed.",
        "patterns": [r"\b18650\b", r"\b(without|no) bis\b", r"\bswollen batter(y|ies)\b", r"\b(loose|bare) (lithium )?cells?\b"],
        "weight": 25,
    },
    {
        "code": "TL-BIS-01", "title": "Mandatory BIS certification for electronics and appliances",
        "category": "Safety & Certification", "severity": "Medium",
        "text": "Products under compulsory registration such as chargers, adapters, LED lamps, electric irons, "
                "heaters, helmets, toys and pressure cookers must carry an ISI mark or BIS R-number in the "
                "listing. Missing certification sends the listing for verification.",
        "patterns": [r"\b(non[- ]?isi|without isi|no isi|uncertified)\b"],
        "weight": 25,
    },
    {
        "code": "TL-TOY-01", "title": "Children's products and toy safety",
        "category": "Safety & Certification", "severity": "High",
        "text": "Toys and products for children under 14 must meet BIS toy safety standards (IS 9873) and "
                "show age grading. Small magnets, button batteries easily accessible to children, and products "
                "with lead paint are not allowed. Recalled children's products are prohibited.",
        "patterns": [r"\b(magnetic balls?|neodymium magnets?)\b.*\b(kids?|children|toy)\b",
                     r"\b(kids?|children|baby|toddler)\b.*\b(button batter(y|ies)|lead paint)\b"],
        "weight": 30,
    },
    {
        "code": "TL-FOOD-01", "title": "Food safety and FSSAI licence",
        "category": "Regulatory Labelling", "severity": "Medium",
        "text": "Food, beverages and supplements must display a valid 14-digit FSSAI licence number, "
                "ingredients, nutritional information, best-before date and allergen warnings. Homemade food "
                "without registration and expired products cannot be sold.",
        "patterns": [r"\b(without|no) fssai\b", r"\bhome ?made\b.*\b(pickle|sweets?|food|snacks?)\b", r"\bexpired\b"],
        "weight": 25,
    },
    {
        "code": "TL-LM-01", "title": "Legal Metrology declarations",
        "category": "Regulatory Labelling", "severity": "Low",
        "text": "Packaged products must declare MRP inclusive of taxes, net quantity, manufacturer or importer "
                "name and address, month and year of manufacture, country of origin and consumer care "
                "details, as required by the Legal Metrology (Packaged Commodities) Rules.",
        "patterns": [r"\bmrp (not|un) ?(printed|mentioned)\b", r"\bcountry of origin (unknown|not mentioned)\b"],
        "weight": 15,
    },
    {
        "code": "TL-HAZ-01", "title": "Hazardous chemicals and dangerous goods",
        "category": "Restricted Item", "severity": "High",
        "text": "Acids, pesticides restricted by the Insecticides Act, flammable gases, pepper spray above "
                "permitted strength, mercury, and other dangerous goods need special compliance review and "
                "cannot be shipped through standard logistics.",
        "patterns": [r"\b(sulphuric|sulfuric|hydrochloric|nitric) acid\b", r"\b(mercury|cyanide|arsenic)\b",
                     r"\b(pesticide|endosulfan|monocrotophos)\b", r"\bpepper spray\b"],
        "weight": 30,
    },
    {
        "code": "TL-ADL-01", "title": "Adult content and sexual wellness",
        "category": "Restricted Item", "severity": "High",
        "text": "Sexually explicit images, pornographic material and obscene titles are prohibited. Sexual "
                "wellness products are allowed only with neutral, non-explicit images and descriptions, and "
                "must not claim to cure sexual dysfunction.",
        "patterns": [r"\b(porn|xxx|explicit (video|content)|nude (photos?|pics))\b",
                     r"\b(sex ?power|stamina) (capsules?|tablets?|booster)\b"],
        "weight": 40,
    },
    {
        "code": "TL-REC-01", "title": "Recalled and unsafe products",
        "category": "Safety & Certification", "severity": "High",
        "text": "Products subject to a manufacturer or government recall, or with known safety defects, must "
                "not be listed. Refurbished items must clearly state refurbished condition and warranty.",
        "patterns": [r"\brecall(ed)?\b", r"\b(defective|faulty) (but|still) works\b"],
        "weight": 35,
    },
    {
        "code": "TL-MIS-01", "title": "Misleading listings, pricing and fake urgency",
        "category": "Misleading Claims", "severity": "Medium",
        "text": "Listings must not use false discounts, fake MRP inflation, fake countdown timers, 'only 1 left' "
                "claims that are untrue, fake reviews or ratings, or images that do not represent the actual "
                "product. Dark patterns are prohibited under the Consumer Protection guidelines on dark patterns.",
        "patterns": [r"\b(9[0-9]) ?% off\b", r"\b(buy|get) (fake )?reviews?\b", r"\b5[- ]star reviews? (for sale|service)\b",
                     r"\bprice (will|may) (double|increase) (in|after)\b"],
        "weight": 20,
    },
    {
        "code": "TL-GAM-01", "title": "Gambling, betting and financial schemes",
        "category": "Prohibited Item", "severity": "High",
        "text": "Lottery tickets, betting tips, satta, guaranteed-return investment schemes, crypto pump "
                "groups, chain marketing and 'double your money' offers are prohibited.",
        "patterns": [r"\b(satta|matka|betting tips?|lottery tickets?|guaranteed returns?|double your money)\b"],
        "weight": 45,
    },
    {
        "code": "TL-IMG-01", "title": "Product image standards",
        "category": "Listing Quality", "severity": "Low",
        "text": "The main image must show the actual product being sold, on a clean background, without "
                "watermarks, contact numbers, other brands' logos, or misleading edits. The image must match "
                "the title and description.",
        "patterns": [r"\b(whatsapp|call) (me|us)? ?(on|at)? ?\+?\d{10}\b"],
        "weight": 15,
    },
]

POLICY_BY_CODE = {p["code"]: p for p in POLICIES}
