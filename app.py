from flask import Flask, request, jsonify, render_template
import gspread
from oauth2client.service_account import ServiceAccountCredentials
from datetime import datetime
import re

app = Flask(__name__)

# --- 📊 Setup Google Sheets ---
scope = ["https://spreadsheets.google.com/feeds", "https://www.googleapis.com/auth/drive"]
creds = ServiceAccountCredentials.from_json_keyfile_name("credentials.json", scope)
client = gspread.authorize(creds)
filename = "NIKIBOT_CHATBOT_TOKO_SEPATU_AsepSupriyadi_22552011203"
sheet_products = client.open(filename).worksheet("products")
sheet_chats = client.open(filename).worksheet("chats")
sheet_context = client.open(filename).worksheet("user_context")

def get_products():
    return sheet_products.get_all_records()

def log_chat(user_message, bot_response):
    sheet_chats.append_row([
        datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        user_message,
        bot_response
    ])

# --- 🧠 Context Helpers ---
def get_user_context(user_id):
    data = sheet_context.get_all_records()
    for row in data:
        if str(row['user_id']) == str(user_id):
            return row['last_product']
    return None

def set_user_context(user_id, last_product):
    data = sheet_context.get_all_records()
    found = False
    for i, row in enumerate(data, start=2):
        if str(row['user_id']) == str(user_id):
            sheet_context.update_cell(i, 2, last_product)
            sheet_context.update_cell(i, 3, datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
            found = True
            break
    if not found:
        sheet_context.append_row([
            user_id,
            last_product,
            datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        ])

# --- 🧠 Rule-based Intent Detection ---
def detect_intent_rule_based(message):
    msg = message.lower().strip()

    # 🔹 PRIORITAS: Cek pola lengkap dulu (lebih spesifik)
    if re.search(r"\bsaya\s+mau\s+beli\b", msg) or re.search(r"\bingin\s+beli\b", msg) or re.search(r"\bmau\s+beli\b", msg):
        return "konfirmasi_beli"

    # 🔹 Setelah itu baru cek kata kunci umum
    rules = {
        "tanya_harga": ["harga", "berapa", "biaya", "ongkos"],
        "tanya_stok": ["stok", "ready", "tersedia", "ada gak", "masih ada"],
        "tanya_ukuran": ["ukuran", "size", "nomor"],
        "beli_produk": ["beli", "pesan", "order"],  # <- sekarang aman karena prioritas “saya mau beli” sudah dicek duluan
        "salam": ["halo", "hai", "pagi", "siang", "sore", "selamat", "malam", "assalamualaikum", "bismillah"],
    }

    for intent, keywords in rules.items():
        for k in keywords:
            if k in msg:
                return intent
    return "other"


# --- 💬 Chatbot Logic ---
def chatbot_rule_based_plus(message, user_id):
    intent = detect_intent_rule_based(message)
    products = get_products()

    for p in products:
        if 'sizes' in p and p['sizes'] is not None:
            if isinstance(p['sizes'], (int, float)):
                # misalnya 404142 → ubah jadi ['40','41','42'] otomatis
                sizes_str = str(int(p['sizes']))
                sizes_split = [sizes_str[i:i+2] for i in range(0, len(sizes_str), 2)]
                p['sizes'] = ",".join(sizes_split)
            elif isinstance(p['sizes'], str):
                # hapus spasi berlebih dan pastikan pakai koma
                p['sizes'] = ",".join(s.strip() for s in p['sizes'].replace(" ", "").split(","))

    msg_lower = message.lower()

    print(f"[User]: {message}")
    print(f"[Detected intent]: {intent}")

    last_product = get_user_context(user_id)

    # 🔹 Tanya Harga
    if intent == "tanya_harga":
        for p in products:
            if p['name'].lower() in msg_lower:
                set_user_context(user_id, p['name'])
                response = f"Harga {p['name']} adalah Rp {p['price']:,}"
                log_chat(message, response)
                return response
        if last_product:
            response = f"Harga {last_product} adalah Rp {next((p['price'] for p in products if p['name'] == last_product), 'tidak diketahui'):,}"
        else:
            response = "Produk mana yang ingin kamu tanyakan harganya?"
        log_chat(message, response)
        return response

    # 🔹 Tanya Stok
    elif intent == "tanya_stok":
        for p in products:
            if p['name'].lower() in msg_lower:
                set_user_context(user_id, p['name'])
                response = f"Stok {p['name']} saat ini ada {p['stock']} pasang."
                log_chat(message, response)
                return response
        if last_product:
            response = f"Stok {last_product} saat ini ada {next((p['stock'] for p in products if p['name'] == last_product), 'tidak diketahui')} pasang."
        else:
            response = "Kamu mau cek stok sepatu apa?"
        log_chat(message, response)
        return response

    # 🔹 Tanya Ukuran
    elif intent == "tanya_ukuran":
        for p in products:
            if p['name'].lower() in msg_lower:
                set_user_context(user_id, p['name'])
                available_sizes = str(p.get('sizes', 'Tidak tersedia')).strip()
                response = f"Ukuran yang tersedia untuk {p['name']} adalah: {available_sizes}"
                log_chat(message, response)
                return response

        if last_product:
            for p in products:
                if p['name'] == last_product:
                    available_sizes = str(p.get('sizes', 'Tidak tersedia')).strip()
                    sizes_list = [s.strip() for s in available_sizes.replace(" ", "").split(",")]

                    # 🧠 Deteksi angka dalam pesan
                    found_sizes = re.findall(r"\d{2}", msg_lower)  # ambil semua angka 2 digit

                    if found_sizes:
                        available = [s for s in found_sizes if s in sizes_list]
                        unavailable = [s for s in found_sizes if s not in sizes_list]

                        if available and not unavailable:
                            response = f"Ya, ukuran {', '.join(available)} tersedia untuk {last_product}."
                        elif available and unavailable:
                            response = (
                                f"Ukuran {', '.join(available)} tersedia, "
                                f"namun ukuran {', '.join(unavailable)} tidak ada untuk {last_product}."
                            )
                        else:
                            response = (
                                f"Ukuran {', '.join(unavailable)} untuk {last_product} tidak tersedia, "
                                f"yang ada hanya {', '.join(sizes_list)}."
                            )
                    else:
                        # Kalau user tidak sebut angka, tampilkan daftar ukuran yang tersedia
                        response = f"Ukuran yang tersedia untuk {last_product} adalah: {', '.join(sizes_list)}"

                    log_chat(message, response)
                    return response
        else:
            response = "Untuk produk apa kamu ingin tahu ukurannya?"
            log_chat(message, response)
            return response
    # 🔹 Konfirmasi Beli (baru)
    elif intent == "konfirmasi_beli":
        contact_number = "083134680342"  # 🆕 Nomor Admin
        for p in products:
            if p['name'].lower() in msg_lower:
                set_user_context(user_id, p['name'])
                response = (
                    f"Baik, untuk sepatu {p['name']} harganya Rp {p['price']:,} "
                    f"dan stoknya masih tersedia {p['stock']} pasang. "
                    f"Silakan hubungi admin kami di {contact_number} untuk melanjutkan pembelian. 🛍️"
                )
                log_chat(message, response)
                return response

        if last_product:
            for p in products:
                if p['name'] == last_product:
                    response = (
                        f"Baik, untuk sepatu {p['name']} harganya Rp {p['price']:,} "
                        f"dan stoknya masih tersedia {p['stock']} pasang. "
                        f"Silakan hubungi admin kami di {contact_number} untuk melanjutkan pembelian. 🛍️"
                    )
                    log_chat(message, response)
                    return response

        response = "Sepatu apa yang ingin kamu beli? 😊"
        log_chat(message, response)
        return response

    # 🔹 Beli Produk (umum)
    elif intent == "beli_produk":
        response = "Baik! Silakan tulis 'Saya mau beli [nama sepatu]' ya."
        log_chat(message, response)
        return response

    # 🔹 Salam
    elif intent == "salam":
        response = "Halo! Selamat datang di Toko Sepatu 👟 Ada yang bisa saya bantu hari ini?"
        log_chat(message, response)
        return response

    # 🔹 Default / Fallback
    else:
        if last_product and re.search(r"(itu|tadi|yang merah|yang biru)", msg_lower):
            response = f"Maksud kamu {last_product}? Untuk produk itu stok dan harga bisa saya bantu cek lagi ya."
        else:
            response = "Maaf, saya belum mengerti pertanyaan kamu 😅"
        log_chat(message, response)
        return response


# --- 🌐 Flask Routes ---
@app.route("/")
def index():
    return render_template("index.html")

@app.route("/chat", methods=["POST"])
def chat():
    user_message = request.json.get("message", "")
    user_id = request.remote_addr
    response = chatbot_rule_based_plus(user_message, user_id)
    return jsonify({"response": response})


if __name__ == "__main__":
    print("🚀 Starting Flask server... Open http://127.0.0.1:5000")
    app.run(debug=True)
