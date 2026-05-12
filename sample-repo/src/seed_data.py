"""Seed data — each static image has hardcoded metadata mapped by filename."""

I = "/static/images"

_META = {
    # Europe
    "paris_france": {"name": "Paris, France", "desc": "The City of Light awaits with iconic landmarks, world-class cuisine, charming cafés, and unforgettable Seine River views", "price": 1299.99, "stock": 20, "cat": "Europe"},
    "santorini_greece": {"name": "Santorini, Greece", "desc": "Stunning cliffside villages, breathtaking sunsets over the Aegean Sea, and the charm of Greek island life", "price": 1599.99, "stock": 15, "cat": "Europe"},
    "rome_italy": {"name": "Rome, Italy", "desc": "Walk through millennia of history, savor authentic Italian cuisine, and marvel at ancient architectural wonders", "price": 1199.99, "stock": 25, "cat": "Europe"},
    "barcelona_spain": {"name": "Barcelona, Spain", "desc": "A vibrant Mediterranean city blending stunning architecture, golden beaches, and a legendary food scene", "price": 1149.99, "stock": 22, "cat": "Europe"},
    "swiss_alps": {"name": "Swiss Alps, Switzerland", "desc": "Snow-capped peaks, pristine alpine lakes, scenic train rides, and cozy mountain village charm", "price": 2199.99, "stock": 12, "cat": "Europe"},
    "amsterdam_netherlands": {"name": "Amsterdam, Netherlands", "desc": "Picturesque canals, world-renowned museums, cycling culture, and a uniquely charming cityscape", "price": 1099.99, "stock": 18, "cat": "Europe"},
    "iceland_ring_road": {"name": "Iceland Ring Road", "desc": "A land of fire and ice — dramatic waterfalls, volcanic landscapes, geysers, and the magical Northern Lights", "price": 2499.99, "stock": 10, "cat": "Europe"},
    # Asia
    "tokyo_japan": {"name": "Tokyo, Japan", "desc": "Where ancient tradition meets cutting-edge modernity — temples, neon streets, and culinary perfection", "price": 1899.99, "stock": 18, "cat": "Asia"},
    "bali_indonesia": {"name": "Bali, Indonesia", "desc": "Lush tropical paradise with terraced rice fields, sacred temples, and world-class surfing", "price": 1099.99, "stock": 30, "cat": "Asia"},
    "kyoto_japan": {"name": "Kyoto, Japan", "desc": "Timeless beauty of traditional Japan — serene gardens, ancient shrines, and centuries-old tea culture", "price": 1799.99, "stock": 14, "cat": "Asia"},
    "ha_long_bay_vietnam": {"name": "Ha Long Bay, Vietnam", "desc": "Emerald waters and thousands of towering limestone islands create one of nature's most stunning seascapes", "price": 899.99, "stock": 22, "cat": "Asia"},
    "maldives": {"name": "Maldives", "desc": "Crystal-clear lagoons, luxury overwater villas, and some of the most pristine beaches on Earth", "price": 3499.99, "stock": 8, "cat": "Asia"},
    "angkor_wat_cambodia": {"name": "Angkor Wat, Cambodia", "desc": "Sunrise over the world's largest religious monument, ancient Khmer temples reclaimed by jungle", "price": 799.99, "stock": 25, "cat": "Asia"},
    "rajasthan_india": {"name": "Rajasthan, India", "desc": "Majestic desert forts, colorful bazaars of Jaipur, camel safaris, and the ornate palaces of Udaipur", "price": 999.99, "stock": 20, "cat": "Asia"},
    # Americas
    "machu_picchu_peru": {"name": "Machu Picchu, Peru", "desc": "Journey to the legendary lost city high in the Andes — ancient ruins, mountain trails, and breathtaking vistas", "price": 1699.99, "stock": 16, "cat": "Americas"},
    "new_york_city_usa": {"name": "New York City, USA", "desc": "The city that never sleeps — iconic skyline, world-class arts, diverse neighborhoods, and endless energy", "price": 1399.99, "stock": 30, "cat": "Americas"},
    "costa_rica_rainforest": {"name": "Costa Rica Rainforest", "desc": "Immerse yourself in one of the world's most biodiverse ecosystems — lush canopy, exotic wildlife, and adventure", "price": 1199.99, "stock": 20, "cat": "Americas"},
    "patagonia_argentina": {"name": "Patagonia, Argentina", "desc": "Earth's last great wilderness — towering glaciers, rugged peaks, and vast untouched landscapes", "price": 2299.99, "stock": 10, "cat": "Americas"},
    "havana_cuba": {"name": "Havana, Cuba", "desc": "Step back in time with colorful colonial streets, vintage cars, live music, and warm Caribbean spirit", "price": 899.99, "stock": 18, "cat": "Americas"},
    "canadian_rockies": {"name": "Canadian Rockies", "desc": "Turquoise lakes, snow-capped peaks, pristine wilderness, and some of North America's most stunning scenery", "price": 1599.99, "stock": 14, "cat": "Americas"},
    "galapagos_islands": {"name": "Galápagos Islands, Ecuador", "desc": "Walk among giant tortoises, swim with sea lions, and witness evolution in action on these enchanted islands", "price": 3199.99, "stock": 8, "cat": "Americas"},
    # Africa
    "serengeti_safari": {"name": "Serengeti Safari, Tanzania", "desc": "Witness the great migration and encounter Africa's iconic wildlife across endless golden savanna", "price": 2899.99, "stock": 12, "cat": "Africa"},
    "cape_town_south_africa": {"name": "Cape Town, South Africa", "desc": "Where mountains meet the ocean — stunning natural beauty, vibrant culture, and world-class wine country", "price": 1399.99, "stock": 20, "cat": "Africa"},
    "marrakech_morocco": {"name": "Marrakech, Morocco", "desc": "Lose yourself in the magic of bustling souks, ornate palaces, aromatic spices, and Moroccan hospitality", "price": 899.99, "stock": 25, "cat": "Africa"},
    "victoria_falls": {"name": "Victoria Falls, Zambia", "desc": "Experience the thundering power of one of the world's most spectacular natural wonders", "price": 1799.99, "stock": 14, "cat": "Africa"},
    "zanzibar_tanzania": {"name": "Zanzibar, Tanzania", "desc": "A tropical island paradise with white sand beaches, turquoise waters, and rich Swahili heritage", "price": 1199.99, "stock": 18, "cat": "Africa"},
    "pyramids_of_giza": {"name": "Pyramids of Giza, Egypt", "desc": "Stand before the last surviving Ancient Wonder and explore thousands of years of Egyptian civilization", "price": 1099.99, "stock": 22, "cat": "Africa"},
    "madagascar_wildlife": {"name": "Madagascar Wildlife", "desc": "Discover a world found nowhere else — unique wildlife, ancient baobab forests, and untouched natural beauty", "price": 2199.99, "stock": 8, "cat": "Africa"},
    # Oceania
    "great_barrier_reef": {"name": "Great Barrier Reef, Australia", "desc": "Dive into the world's largest coral reef system — vibrant marine life and unforgettable underwater beauty", "price": 2099.99, "stock": 15, "cat": "Oceania"},
    "queenstown_nz": {"name": "Queenstown, New Zealand", "desc": "The adventure capital of the world — stunning lake views, mountain thrills, and breathtaking landscapes", "price": 1899.99, "stock": 16, "cat": "Oceania"},
    "sydney_australia": {"name": "Sydney, Australia", "desc": "Iconic harbor city with world-famous landmarks, golden beaches, and a vibrant cosmopolitan culture", "price": 1599.99, "stock": 20, "cat": "Oceania"},
    "fiji_islands": {"name": "Fiji Islands", "desc": "Escape to turquoise lagoons, palm-fringed beaches, and the warmest hospitality in the South Pacific", "price": 2299.99, "stock": 12, "cat": "Oceania"},
    "bora_bora": {"name": "Bora Bora, French Polynesia", "desc": "The ultimate tropical luxury — overwater villas, a stunning lagoon, and Polynesian paradise", "price": 4199.99, "stock": 6, "cat": "Oceania"},
    "rotorua_nz": {"name": "Rotorua, New Zealand", "desc": "A geothermal wonderland of bubbling mud pools, erupting geysers, and rich Māori cultural heritage", "price": 1299.99, "stock": 18, "cat": "Oceania"},
    "uluru_australia": {"name": "Uluru, Australia", "desc": "Witness the sacred red monolith glowing at sunset in the heart of the Australian outback", "price": 1499.99, "stock": 14, "cat": "Oceania"},
    # Caribbean
    "turks_caicos": {"name": "Turks & Caicos", "desc": "Powder-white sand, crystal-clear waters, and serene luxury on some of the Caribbean's finest beaches", "price": 2499.99, "stock": 10, "cat": "Caribbean"},
    "st_lucia": {"name": "St. Lucia", "desc": "Dramatic volcanic peaks rising from the sea, lush rainforests, and romantic Caribbean sunsets", "price": 1899.99, "stock": 14, "cat": "Caribbean"},
    "jamaica": {"name": "Jamaica", "desc": "Reggae rhythms, tropical waterfalls, jerk cuisine, and the laid-back spirit of island life", "price": 1199.99, "stock": 22, "cat": "Caribbean"},
    "aruba": {"name": "Aruba", "desc": "Year-round sunshine, stunning beaches, and a perfect blend of relaxation and island adventure", "price": 1599.99, "stock": 16, "cat": "Caribbean"},
    "bermuda": {"name": "Bermuda", "desc": "Pink sand beaches, pastel-colored houses, crystal caves, and a unique blend of British and island charm", "price": 1799.99, "stock": 12, "cat": "Caribbean"},
    "bahamas": {"name": "Bahamas", "desc": "Over 700 islands of paradise — crystal-clear waters, vibrant marine life, and endless tropical beauty", "price": 1699.99, "stock": 18, "cat": "Caribbean"},
    # Middle East
    "dubai_uae": {"name": "Dubai, UAE", "desc": "A futuristic metropolis of record-breaking architecture, luxury shopping, and desert adventures", "price": 1799.99, "stock": 20, "cat": "Middle East"},
    "petra_jordan": {"name": "Petra, Jordan", "desc": "Discover the rose-red ancient city carved into sandstone cliffs — one of the New Seven Wonders of the World", "price": 1299.99, "stock": 16, "cat": "Middle East"},
    "istanbul_turkey": {"name": "Istanbul, Turkey", "desc": "Where East meets West — magnificent mosques, grand bazaars, and a rich tapestry of cultures and flavors", "price": 999.99, "stock": 24, "cat": "Middle East"},
    "oman_fjords": {"name": "Oman Fjords", "desc": "Dramatic coastal fjords, traditional dhow cruises, and the unspoiled beauty of the Arabian Peninsula", "price": 1599.99, "stock": 10, "cat": "Middle East"},
    "jerusalem_israel": {"name": "Jerusalem, Israel", "desc": "Three thousand years of sacred history — holy sites, ancient walls, and a deeply layered cultural experience", "price": 1199.99, "stock": 18, "cat": "Middle East"},
    "cappadocia_turkey": {"name": "Cappadocia, Turkey", "desc": "Surreal landscapes of fairy chimneys, hot air balloon rides at sunrise, and ancient cave dwellings", "price": 1099.99, "stock": 20, "cat": "Middle East"},
    # Adventure
    "antarctica": {"name": "Antarctica Expedition", "desc": "Set foot on Earth's last untouched continent — penguin colonies, towering icebergs, and polar wilderness", "price": 8999.99, "stock": 4, "cat": "Adventure"},
    "everest_base_camp": {"name": "Everest Base Camp Trek", "desc": "Trek through the Himalayas to the foot of the world's tallest peak — an epic high-altitude adventure", "price": 3499.99, "stock": 8, "cat": "Adventure"},
    "amazon_rainforest": {"name": "Amazon Rainforest, Brazil", "desc": "Explore the world's most biodiverse ecosystem — river journeys, exotic wildlife, and dense jungle canopy", "price": 2199.99, "stock": 12, "cat": "Adventure"},
    "northern_norway_aurora": {"name": "Northern Norway Aurora", "desc": "Chase the Northern Lights across Arctic skies — a magical natural light show in the frozen north", "price": 2799.99, "stock": 10, "cat": "Adventure"},
    "kilimanjaro": {"name": "Kilimanjaro Summit, Tanzania", "desc": "Climb Africa's highest peak through five climate zones to a triumphant sunrise at the summit", "price": 3999.99, "stock": 6, "cat": "Adventure"},
}

# Build PRODUCTS list from the metadata — image_url points to the static file
PRODUCTS = [
    {
        "name": m["name"],
        "description": m["desc"],
        "price": m["price"],
        "stock": m["stock"],
        "category": m["cat"],
        "image_url": f"{I}/{key}.jpg",
    }
    for key, m in _META.items()
]

CUSTOMERS = [
    {"email": "alice@example.com", "name": "Alice Johnson", "phone": "555-0101", "address": "123 Main St", "city": "Seattle", "state": "WA", "zip_code": "98101"},
    {"email": "bob@example.com", "name": "Bob Smith", "phone": "555-0102", "address": "456 Oak Ave", "city": "Portland", "state": "OR", "zip_code": "97201"},
    {"email": "carol@example.com", "name": "Carol Williams", "phone": "555-0103", "address": "789 Pine Rd", "city": "San Francisco", "state": "CA", "zip_code": "94102"},
    {"email": "dave@example.com", "name": "Dave Brown", "phone": "555-0104", "address": "321 Elm St", "city": "Austin", "state": "TX", "zip_code": "73301"},
    {"email": "eve@example.com", "name": "Eve Davis", "phone": "555-0105", "address": "654 Maple Dr", "city": "Denver", "state": "CO", "zip_code": "80201"},
]
