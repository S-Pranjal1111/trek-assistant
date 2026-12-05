"""Sample agency data for demos. Every price here is a made-up example, not a real quote."""

SAMPLE_BUSINESS = {
    "name": "Himal Demo Treks",
    "about": "A Pokhara trekking agency (demo data). We run guided treks in the Annapurna, Everest and "
             "Manaslu regions, plus custom tours and holidays in Nepal.",
    "location": "Lakeside, Pokhara, Nepal. We can also meet guests in Kathmandu by appointment.",
    "office_hours": "Sunday to Friday, 9:00 to 18:00 Nepal time. Closed Saturdays.",
    "contact": "WhatsApp or phone during office hours; messages after hours are answered the next working "
               "morning. 24-hour emergency line for guests on trek: +977 9800000000 (sample number).",
    "booking_process": "Guests share their name, trek, start date, group size and WhatsApp number. Our team checks "
                       "guide availability and confirms by WhatsApp or email with a final quote. A booking is only "
                       "confirmed once our team confirms it in writing.",
    "payment_policy": "A 20% deposit confirms the booking, the rest is paid on arrival in Pokhara. Our team sends "
                      "payment details only after confirming the booking. Never send money to anyone else.",
    "cancellation_policy": "Free cancellation up to 30 days before the start date. 50% of the deposit is refunded "
                           "between 30 and 14 days. No refund within 14 days, but the date can be moved once.",
    "extra_info": "All prices are per person in US dollars and are SAMPLE prices for this demo. Prices for groups "
                  "of 5 or more, private jeep transfers and custom itineraries are quoted by our team. Since April "
                  "2023, foreign trekkers in most of Nepal's trekking areas must go with a licensed guide.",
}

SAMPLE_TREKS = [
    {
        "name": "Annapurna Base Camp Trek",
        "region": "Annapurna",
        "days": "10 days from Pokhara (7 to 12 possible)",
        "max_altitude": "4,130 m (Annapurna Base Camp)",
        "difficulty": "Moderate. No technical climbing; long days of stone steps.",
        "best_season": "March to May, and late September to November",
        "price": "1 person: $890; 2 to 4 people: $740 each (sample prices)",
        "includes": "Licensed English-speaking guide, ACAP permit and TIMS card, teahouse rooms, three meals a day "
                    "on trek, Pokhara to trailhead and back by shared jeep",
        "excludes": "International flights, Nepal visa, travel insurance (must cover helicopter rescue to 5,000 m), "
                    "porter ($25 per day, carries up to 20 kg for two people), hot showers, Wi-Fi and charging, "
                    "drinks and snacks, tips",
        "itinerary": "Day 1: Pokhara to Nayapul by jeep, trek to Ulleri. Day 2: Ghorepani. Day 3: Poon Hill sunrise, "
                     "Tadapani. Day 4: Chhomrong. Day 5: Bamboo. Day 6: Deurali. Day 7: Annapurna Base Camp via "
                     "Machhapuchhre Base Camp. Day 8: back to Bamboo. Day 9: Jhinu Danda hot springs. "
                     "Day 10: trek to Siwai, jeep to Pokhara.",
        "notes": "Avalanche risk on the Deurali section after heavy snow (mostly January to March); guides may "
                 "change the route on the day.",
    },
    {
        "name": "Mardi Himal Trek",
        "region": "Annapurna",
        "days": "5 days from Pokhara",
        "max_altitude": "4,500 m (Mardi Himal viewpoint); 3,580 m (High Camp)",
        "difficulty": "Moderate. One long, steep summit-day climb.",
        "best_season": "March to May, and October to December",
        "price": "1 person: $520; 2 to 4 people: $430 each (sample prices)",
        "includes": "Licensed guide, ACAP permit and TIMS card, teahouse rooms, three meals a day, jeep transfers",
        "excludes": "Travel insurance, porter ($25 per day), drinks, hot showers, tips",
        "itinerary": "Day 1: jeep to Kande, trek to Forest Camp. Day 2: Low Camp. Day 3: High Camp. "
                     "Day 4: sunrise at the viewpoint, down to Siding village. Day 5: jeep to Pokhara.",
        "notes": "Good short trek with big mountain views. Teahouses at High Camp fill up in October.",
    },
    {
        "name": "Ghorepani Poon Hill Trek",
        "region": "Annapurna",
        "days": "4 days from Pokhara",
        "max_altitude": "3,210 m (Poon Hill)",
        "difficulty": "Easy to moderate. Suitable for families and first-time trekkers.",
        "best_season": "All year; clearest views October to April",
        "price": "1 person: $390; 2 to 4 people: $320 each (sample prices)",
        "includes": "Licensed guide, ACAP permit and TIMS card, teahouse rooms, three meals a day, jeep transfers",
        "excludes": "Travel insurance, porter ($25 per day), drinks, tips",
        "itinerary": "Day 1: jeep to Nayapul, trek to Ulleri. Day 2: Ghorepani. Day 3: Poon Hill sunrise, "
                     "Tadapani. Day 4: Ghandruk, jeep to Pokhara.",
        "notes": "Children over 8 do well on this trek.",
    },
    {
        "name": "Annapurna Circuit Trek",
        "region": "Annapurna",
        "days": "14 days from Kathmandu",
        "max_altitude": "5,416 m (Thorong La pass)",
        "difficulty": "Strenuous. High pass; good fitness and acclimatization days needed.",
        "best_season": "Late March to May, and October to mid-November",
        "price": "1 person: $1,390; 2 to 4 people: $1,150 each (sample prices)",
        "includes": "Licensed guide, ACAP permit and TIMS card, teahouse rooms, three meals a day on trek, "
                    "Kathmandu to Besisahar by bus, jeep to Chame, Jomsom to Pokhara flight",
        "excludes": "Travel insurance with high-altitude rescue, porter ($25 per day), drinks, tips",
        "itinerary": "Day 1: Kathmandu to Chame. Days 2 to 4: Pisang, Manang. Day 5: acclimatization in Manang. "
                     "Days 6 to 7: Yak Kharka, Thorong Phedi. Day 8: cross Thorong La, down to Muktinath. "
                     "Days 9 to 13: Kali Gandaki valley to Jomsom. Day 14: fly Jomsom to Pokhara.",
        "notes": "Thorong La can close after snowfall. Jomsom flights are often delayed by wind; keep a spare day.",
    },
    {
        "name": "Everest Base Camp Trek",
        "region": "Everest (Khumbu)",
        "days": "12 days from Kathmandu",
        "max_altitude": "5,364 m (Everest Base Camp); 5,545 m (Kala Patthar)",
        "difficulty": "Strenuous. High altitude for many days.",
        "best_season": "March to May, and October to November",
        "price": "1 person: $1,650; 2 to 4 people: $1,450 each (sample prices)",
        "includes": "Licensed guide, Sagarmatha National Park and local permits, teahouse rooms, three meals a day, "
                    "Kathmandu to Lukla return flights",
        "excludes": "Travel insurance with helicopter rescue, porter ($30 per day), drinks, hot showers, tips",
        "itinerary": "Day 1: fly to Lukla, trek to Phakding. Day 2: Namche Bazaar. Day 3: rest in Namche. "
                     "Day 4: Tengboche. Day 5: Dingboche. Day 6: rest in Dingboche. Day 7: Lobuche. "
                     "Day 8: Gorak Shep and Base Camp. Day 9: Kala Patthar, down to Pheriche. Days 10 to 11: "
                     "back to Lukla. Day 12: fly to Kathmandu.",
        "notes": "In peak season, Lukla flights may leave from Ramechhap (4 to 5 hours' drive from Kathmandu).",
    },
    {
        "name": "Manaslu Circuit Trek",
        "region": "Manaslu",
        "days": "14 days from Kathmandu",
        "max_altitude": "5,106 m (Larkya La pass)",
        "difficulty": "Strenuous. Remote, with long days.",
        "best_season": "March to May, and late September to November",
        "price": "Quoted by our team (special restricted-area permit; minimum 2 trekkers)",
        "includes": "Licensed guide, restricted-area permit, MCAP and ACAP permits, teahouse rooms, meals, transport",
        "excludes": "Travel insurance with high-altitude rescue, porter, drinks, tips",
        "itinerary": "Kathmandu to Machha Khola by jeep, up the Budhi Gandaki valley to Samagaun with an "
                     "acclimatization day, cross Larkya La, down to Dharapani and back by jeep. Full day-by-day "
                     "plan sent by our team.",
        "notes": "Restricted area: at least 2 trekkers and a licensed guide are required by law.",
    },
]

SAMPLE_FAQS = [
    {"question": "Do I need a guide?",
     "answer": "Yes. Since April 2023, foreign trekkers in most trekking areas of Nepal must trek with a licensed "
               "guide. All our treks include one."},
    {"question": "Can you arrange airport pickup and hotels?",
     "answer": "Yes, our team can add Kathmandu or Pokhara airport pickup and hotel nights; they quote these "
               "separately."},
    {"question": "What about altitude sickness?",
     "answer": "Our itineraries include acclimatization days and our guides are trained in first aid. If a trekker "
               "feels unwell, the guide takes them down. Insurance that covers helicopter rescue is required for "
               "treks above 4,000 m."},
    {"question": "Can I rent gear?",
     "answer": "Yes. Sleeping bags and down jackets can be rented in Pokhara for about $2 to $3 per day each."},
]


def seed_if_empty(db) -> bool:
    if not db.is_empty():
        return False
    db.save_business(SAMPLE_BUSINESS)
    for trek in SAMPLE_TREKS:
        db.save_trek(trek)
    db.replace_faqs(SAMPLE_FAQS)
    return True
