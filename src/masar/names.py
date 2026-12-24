"""Finding an area by the name people use, in Arabic or English.

The census names small areas, and its Arabic drops hamzas and dots. People say "Maadi", so
districts are searched too, by the English names on Cairo's own signs and maps.
"""

from __future__ import annotations

from .network import Census

LETTERS = str.maketrans("أإآٱةىؤئ", "ااااهيوي", "ًٌٍَُِّْـ")
OFFICE = ("قسم شرطه ", "قسم ", "مركز ")  # "police district of", as the census puts it
DISTRICTS = {
    "15 مايو": "15th of May",
    "الازبكيه": "Azbakeya",
    "الاميريه": "Amireya",
    "الاهرام": "Haram",
    "البساتين": "Basatin",
    "التبين": "Tebbin",
    "الجماليه": "Gamaleya",
    "الجيزه": "Giza",
    "الحوامديه": "Hawamdeya",
    "الخانكه": "Khanka",
    "الخصوص": "Khosous",
    "الخليفه": "Khalifa",
    "الدرب الاحمر": "Darb El Ahmar",
    "الدقى": "Dokki",
    "الزاويه الحمراء": "Zawya El Hamra",
    "الزمالك": "Zamalek",
    "الزيتون": "Zeitoun",
    "الساحل": "Sahel",
    "السيده زينب": "Sayeda Zeinab",
    "الشرابيه": "Sharabeya",
    "الشروق": "Shorouk",
    "الشيخ زايد": "Sheikh Zayed",
    "الطالبيه": "Talbeya",
    "الظاهر": "Daher",
    "العبور": "Obour",
    "العجوزه": "Agouza",
    "العمرانيه": "Omraneya",
    "المرج": "Marg",
    "المطريه": "Matareya",
    "المعادى": "Maadi",
    "المعصره": "Maasara",
    "المقطم": "Mokattam",
    "الموسكى": "Mosky",
    "النزهه": "Nozha",
    "الواحات البحريه": "Bahareya Oasis",
    "الوايلى": "Waily",
    "الوراق": "Warraq",
    "امبابه": "Imbaba",
    "اول 6 اكتوبر": "6th of October 1",
    "اول السلام": "Salam 1",
    "اول بنها": "Benha 1",
    "اول شبرا الخيمه": "Shubra El Kheima 1",
    "اول مدينه نصر": "Nasr City 1",
    "باب الشعريه": "Bab El Shaareya",
    "بدر": "Badr",
    "بولاق": "Bulaq",
    "بولاق الدكرور": "Bulaq El Dakrour",
    "ثالث 6 أكتوبر": "6th of October 3",
    "ثان 6 اكتوبر": "6th of October 2",
    "ثان السلام": "Salam 2",
    "ثان شبرا الخيمه": "Shubra El Kheima 2",
    "ثان مدينه نصر": "Nasr City 2",
    "ثانى بنها": "Benha 2",
    "حدائق القبه": "Hadayek El Kobba",
    "حلوان": "Helwan",
    "دار السلام": "Dar El Salam",
    "روض الفرج": "Rod El Farag",
    "شبرا": "Shubra",
    "التجمع الاول": "New Cairo 1",
    "التجمع الخامس": "New Cairo, Fifth Settlement",
    "القطاميه": "Katameya",
    "طره": "Tora",
    "عابدين": "Abdeen",
    "عين شمس": "Ain Shams",
    "قصر النيل": "Kasr El Nil",
    "قليوب": "Qalyub",
    "قها": "Qaha",
    "مصر الجديده": "Heliopolis",
    "مصر القديمه": "Old Cairo",
    "منشاه ناصر": "Manshiyat Nasser",
    "ابو النمرس": "Abu El Nomros",
    "اطفيح": "Atfih",
    "البدرشين": "Badrashin",
    "الصف": "El Saff",
    "العياط": "Ayat",
    "القناطر الخيريه": "Qanater El Khayreya",
    "اوسيم": "Ausim",
    "بنها": "Benha",
    "شبين القناطر": "Shibin El Qanater",
    "طوخ": "Tukh",
    "كرداسه": "Kerdasa",
    "كفر شكر": "Kafr Shukr",
    "منشاه القناطر": "Manshiyat El Qanater",
}
SAID = {  # what people say, and the district it means
    "الهرم": "الاهرام",
    "pyramids": "haram",
    "وسط البلد": "قصر النيل",
    "التحرير": "قصر النيل",
    "downtown": "kasr el nil",
    "tahrir": "kasr el nil",
    "رمسيس": "الازبكيه",
    "ramses": "azbakeya",
    "العتبه": "الموسكى",
    "attaba": "mosky",
    "اكتوبر": "ثان 6 اكتوبر",
    "6th of october": "6th of october 2",
    "مدينه نصر": "اول مدينه نصر",
    "nasr city": "nasr city 1",
}


def plain(text: str) -> str:
    """The name without the marks that people leave out."""
    return " ".join(str(text).translate(LETTERS).casefold().split())


def district(text: str) -> tuple[str, str]:
    """A census district's name in Arabic, without the police district, and in English."""
    text = str(text)
    for office in OFFICE:
        text = text.removeprefix(office)
    return text, DISTRICTS.get(text, "")


def search(census: Census, text: str) -> list[int]:
    """Areas called this, best match first: the area itself, then its district, then parts of
    either name. Among equals, the area with more people comes first."""
    want = plain(text)
    if not want:
        return []
    want = {plain(k): plain(v) for k, v in SAID.items()}.get(want, want)
    ranked = []
    for i, people in enumerate(census.people):
        own = [plain(n) for n in (census.name[i], census.name_en[i]) if n]
        wide = [plain(n) for n in district(census.district[i]) if n]
        for rank, hit in enumerate(
            (
                want in own,
                want in wide,
                any(n.startswith(want) for n in wide),
                any(n.startswith(want) for n in own),
                any(want in n for n in (*own, *wide)),
            )
        ):
            if hit:
                ranked.append((rank, -people, i))
                break
    return [i for _, _, i in sorted(ranked)]
