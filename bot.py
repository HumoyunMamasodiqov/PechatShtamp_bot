import logging
import sqlite3
from datetime import datetime
from telegram import Update, ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ConversationHandler, CallbackContext, CallbackQueryHandler

# State lar
PHONE, NAME, GENDER, BIRTH_DATE, REGION, ADDRESS, MAIN_MENU = range(7)
ADMIN_PASSWORD, ADMIN_MAIN, ADD_PRODUCT_NAME, ADD_PRODUCT_DESC, ADD_PRODUCT_PRICE, ADD_PRODUCT_CATEGORY, ADD_PRODUCT_IMAGE = range(7, 14)
PRODUCT_SELECTION, ORDER_QUANTITY, ORDER_ADDRESS, ORDER_CONFIRM = range(14, 18)

# O'zbekiston viloyatlari
REGIONS = [
    "Toshkent", "Andijon", "Buxoro", "Farg'ona", "Jizzax", 
    "Xorazm", "Namangan", "Navoiy", "Qashqadaryo", 
    "Samarqand", "Sirdaryo", "Surxondaryo"
]

# Ma'lumotlar bazasi
def init_db():
    conn = sqlite3.connect('pechat_shtamp.db')
    cursor = conn.cursor()
    
    # Foydalanuvchilar jadvali
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            telegram_id INTEGER UNIQUE,
            phone TEXT,
            name TEXT,
            gender TEXT,
            birth_date TEXT,
            region TEXT,
            address TEXT,
            registered_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Mahsulotlar jadvali
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            description TEXT,
            price REAL,
            image TEXT,
            category TEXT,
            created_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            active INTEGER DEFAULT 1
        )
    ''')
    
    # Buyurtmalar jadvali
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            product_id INTEGER,
            quantity INTEGER DEFAULT 1,
            total_price REAL,
            status TEXT DEFAULT 'pending',
            address TEXT,
            phone TEXT,
            notes TEXT,
            order_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id),
            FOREIGN KEY (product_id) REFERENCES products (id)
        )
    ''')
    
    conn.commit()
    conn.close()

# ==================== START VA RO'YXATDAN O'TISH ====================

async def start(update: Update, context: CallbackContext):
    """Start komandasi"""
    telegram_id = update.effective_user.id
    
    # Foydalanuvchi bazada bormi?
    conn = sqlite3.connect('pechat_shtamp.db')
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM users WHERE telegram_id = ?', (telegram_id,))
    user = cursor.fetchone()
    conn.close()
    
    if user:
        # Oldin ro'yxatdan o'tgan
        await update.message.reply_text("✅ Siz avval ro'yxatdan o'tgansiz. Asosiy menyuga xush kelibsiz!")
        return await show_main_menu(update, context)
    else:
        # Yangi foydalanuvchi
        button = KeyboardButton("📱 Telefon raqamni yuborish", request_contact=True)
        reply_markup = ReplyKeyboardMarkup([[button]], resize_keyboard=True)
        
        await update.message.reply_text(
            "⚡️ Assalomu alaykum! Pechat Shtamp botiga xush kelibsiz!\n"
            "1 kunda tayyor! 🚛 O'zbekiston bo'ylab yetkazib berish.\n"
            "✅ Kafolatli\n\n"
            "Iltimos, telefon raqamingizni yuboring:",
            reply_markup=reply_markup
        )
        return PHONE

async def get_contact(update: Update, context: CallbackContext):
    """Telefon raqamni olish"""
    phone = ""
    
    if update.message.contact:
        phone = update.message.contact.phone_number
    elif update.message.text:
        phone = update.message.text
    else:
        await update.message.reply_text("❌ Iltimos, telefon raqamingizni yuboring!")
        return PHONE
    
    # Telefon raqamni tekshirish
    if not phone.replace('+', '').replace(' ', '').isdigit():
        await update.message.reply_text("❌ Iltimos, to'g'ri telefon raqam kiriting!")
        return PHONE
    
    context.user_data['phone'] = phone
    
    await update.message.reply_text(
        "Ism va familiyangizni kiriting:\nMisol: Ali Valiyev",
        reply_markup=ReplyKeyboardMarkup([["◀️ Ortga"]], resize_keyboard=True)
    )
    return NAME

async def get_name(update: Update, context: CallbackContext):
    """Ism familiya"""
    if update.message.text == "◀️ Ortga":
        button = KeyboardButton("📱 Telefon raqamni yuborish", request_contact=True)
        reply_markup = ReplyKeyboardMarkup([[button]], resize_keyboard=True)
        await update.message.reply_text("Iltimos, telefon raqamingizni yuboring:", reply_markup=reply_markup)
        return PHONE
    
    name = update.message.text.strip()
    if len(name) < 3:
        await update.message.reply_text("❌ Iltimos, to'liq ism va familiya kiriting!")
        return NAME
    
    context.user_data['name'] = name
    
    keyboard = [["Erkak", "Ayol"], ["◀️ Ortga"]]
    reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
    await update.message.reply_text("Jinsingizni tanlang:", reply_markup=reply_markup)
    return GENDER

async def get_gender(update: Update, context: CallbackContext):
    """Jins"""
    if update.message.text == "◀️ Ortga":
        await update.message.reply_text("Ism va familiyangizni kiriting:\nMisol: Ali Valiyev")
        return NAME
    
    gender = update.message.text
    if gender not in ["Erkak", "Ayol"]:
        await update.message.reply_text("❌ Iltimos, 'Erkak' yoki 'Ayol' tanlang!")
        return GENDER
    
    context.user_data['gender'] = gender
    await update.message.reply_text(
        "Tug'ilgan kuningizni kiriting (kun.oy.yil):\nMisol uchun: 26.12.1990",
        reply_markup=ReplyKeyboardMarkup([["◀️ Ortga"]], resize_keyboard=True)
    )
    return BIRTH_DATE

async def get_birth_date(update: Update, context: CallbackContext):
    """Tug'ilgan sana"""
    if update.message.text == "◀️ Ortga":
        keyboard = [["Erkak", "Ayol"], ["◀️ Ortga"]]
        reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
        await update.message.reply_text("Jinsingizni tanlang:", reply_markup=reply_markup)
        return GENDER
    
    birth_date = update.message.text.strip()
    
    # Sana formatini tekshirish
    try:
        # . bilan ajratilganligini tekshirish
        if '.' not in birth_date:
            raise ValueError
        
        parts = birth_date.split('.')
        if len(parts) != 3:
            raise ValueError
        
        day_str, month_str, year_str = parts
        
        # Raqam ekanligini tekshirish
        if not (day_str.isdigit() and month_str.isdigit() and year_str.isdigit()):
            raise ValueError
        
        day = int(day_str)
        month = int(month_str)
        year = int(year_str)
        
        # Sana mantiqiy ekanligini tekshirish
        if not (1 <= day <= 31 and 1 <= month <= 12 and 1900 <= year <= 2024):
            raise ValueError
            
    except Exception as e:
        await update.message.reply_text("❌ Iltimos, to'g'ri formatda kiriting!\nMisol: 26.12.1990")
        return BIRTH_DATE
    
    context.user_data['birth_date'] = birth_date
    
    # Viloyatlar keyboard
    regions_buttons = [REGIONS[i:i+2] for i in range(0, len(REGIONS), 2)]
    regions_buttons.append(["◀️ Ortga"])
    
    reply_markup = ReplyKeyboardMarkup(regions_buttons, resize_keyboard=True)
    await update.message.reply_text("Qayerda istiqomat qilasiz? (Viloyatni tanlang):", reply_markup=reply_markup)
    
    return REGION

async def get_region(update: Update, context: CallbackContext):
    """Viloyat"""
    text = update.message.text
    
    if text == "◀️ Ortga":
        await update.message.reply_text(
            "Tug'ilgan kuningizni kiriting (kun.oy.yil):\nMisol uchun: 26.12.1990",
            reply_markup=ReplyKeyboardMarkup([["◀️ Ortga"]], resize_keyboard=True)
        )
        return BIRTH_DATE
    
    # Textni tekshirish
    if text not in REGIONS:
        await update.message.reply_text("❌ Iltimos, ro'yxatdagi viloyatlardan birini tanlang.")
        
        # Qayta viloyatlar ro'yxatini ko'rsatish
        regions_buttons = [REGIONS[i:i+2] for i in range(0, len(REGIONS), 2)]
        regions_buttons.append(["◀️ Ortga"])
        reply_markup = ReplyKeyboardMarkup(regions_buttons, resize_keyboard=True)
        await update.message.reply_text("Viloyatni tanlang:", reply_markup=reply_markup)
        
        return REGION
    
    context.user_data['region'] = text
    
    # Manzil so'rash
    await update.message.reply_text(
        "📍 Iltimos, to'liq manzilingizni kiriting:\n"
        "Misol: Toshkent shahar, Yunusobod tumani, 5-kvartal, 45-uy",
        reply_markup=ReplyKeyboardMarkup([["◀️ Ortga"]], resize_keyboard=True)
    )
    return ADDRESS

async def get_address(update: Update, context: CallbackContext):
    """Manzilni olish"""
    if update.message.text == "◀️ Ortga":
        # Qayta viloyatlar ro'yxatini ko'rsatish
        regions_buttons = [REGIONS[i:i+2] for i in range(0, len(REGIONS), 2)]
        regions_buttons.append(["◀️ Ortga"])
        reply_markup = ReplyKeyboardMarkup(regions_buttons, resize_keyboard=True)
        await update.message.reply_text("Viloyatni tanlang:", reply_markup=reply_markup)
        return REGION
    
    address = update.message.text.strip()
    if len(address) < 5:
        await update.message.reply_text("❌ Iltimos, to'liq manzil kiriting!")
        return ADDRESS
    
    context.user_data['address'] = address
    
    # Ma'lumotlarni saqlash
    telegram_id = update.effective_user.id
    user_data = context.user_data
    
    # Barcha ma'lumotlar borligini tekshirish
    required_fields = ['phone', 'name', 'gender', 'birth_date', 'region', 'address']
    for field in required_fields:
        if field not in user_data:
            await update.message.reply_text(f"❌ Ma'lumotlar to'liq emas. Qaytadan boshlang.")
            return await start(update, context)
    
    conn = sqlite3.connect('pechat_shtamp.db')
    cursor = conn.cursor()
    
    try:
        cursor.execute('''
            INSERT INTO users (telegram_id, phone, name, gender, birth_date, region, address)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (telegram_id, user_data['phone'], user_data['name'], 
              user_data['gender'], user_data['birth_date'], user_data['region'], user_data['address']))
        
        conn.commit()
        
        # Tabriklash xabari
        await update.message.reply_text(
            "🎉 Tabriklaymiz!\n"
            "Muvaffaqiyatli ro'yxatdan o'tdingiz.\n"
            "Barcha xabarnomalar sizga bot orqali yuboriladi.",
            reply_markup=ReplyKeyboardMarkup([["🏠 Asosiy menyu"]], resize_keyboard=True)
        )
        
        # Ma'lumotlarni tozalash
        context.user_data.clear()
        
    except Exception as e:
        await update.message.reply_text(f"❌ Xatolik yuz berdi: {str(e)}")
        return await start(update, context)
    finally:
        conn.close()
    
    return await show_main_menu(update, context)

# ==================== ASOSIY MENYU ====================

async def show_main_menu(update: Update, context: CallbackContext):
    """Asosiy menyuni ko'rsatish"""
    keyboard = [
        ["🛒 Buyurtma berish"],
        ["📦 Mening buyurtmalarim", "💰 Narxlar"],
        ["📋 Mahsulotlar", "📞 Murojat"],
        ["👤 Admin panel"]
    ]
    reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
    
    if update.message:
        await update.message.reply_text("🏠 Asosiy menyu:", reply_markup=reply_markup)
    elif update.callback_query:
        await update.callback_query.message.reply_text("🏠 Asosiy menyu:", reply_markup=reply_markup)
    
    return MAIN_MENU

async def handle_main_menu(update: Update, context: CallbackContext):
    """Asosiy menyu handlerlari"""
    text = update.message.text
    
    if text == "🛒 Buyurtma berish":
        return await show_categories_for_order(update, context)
    elif text == "📦 Mening buyurtmalarim":
        return await show_my_orders(update, context)
    elif text == "💰 Narxlar":
        return await show_prices(update, context)
    elif text == "📋 Mahsulotlar":
        return await show_categories_for_viewing(update, context)
    elif text == "📞 Murojat":
        await update.message.reply_text(
            "📞 Murojat uchun:\n\n"
            "📱 Telefon: 952608886\n"
            "📱 Qo'shimcha: +998 90 123 45 67\n\n"
            "🕒 Ish vaqti: 9:00 - 18:00\n"
            "📍 Manzil: Toshkent shahar"
        )
        return MAIN_MENU
    elif text == "👤 Admin panel":
        return await admin_command(update, context)
    elif text == "🏠 Asosiy menyu":
        return await show_main_menu(update, context)
    
    return MAIN_MENU

# ==================== MAHSULOTLARNI KO'RISH ====================

async def show_categories_for_viewing(update: Update, context: CallbackContext):
    """Mahsulotlarni ko'rish uchun kategoriyalarni ko'rsatish"""
    conn = sqlite3.connect('pechat_shtamp.db')
    cursor = conn.cursor()
    cursor.execute("SELECT DISTINCT category FROM products WHERE active = 1 AND category IS NOT NULL")
    categories = cursor.fetchall()
    conn.close()
    
    if not categories:
        await update.message.reply_text("❌ Hozircha mahsulotlar mavjud emas.")
        return MAIN_MENU
    
    keyboard = []
    for cat in categories:
        if cat[0]:
            keyboard.append([InlineKeyboardButton(
                f"📁 {cat[0]}", 
                callback_data=f"view_cat_{cat[0]}"
            )])
    
    keyboard.append([InlineKeyboardButton("📋 Barcha mahsulotlar", callback_data="view_all_products")])
    keyboard.append([InlineKeyboardButton("◀️ Ortga", callback_data="back_to_main")])
    
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text(
        "Mahsulotlarni ko'rish uchun kategoriyani tanlang:", 
        reply_markup=reply_markup
    )
    
    return MAIN_MENU

async def show_all_products_view(update: Update, context: CallbackContext):
    """Barcha mahsulotlarni ko'rsatish"""
    query = update.callback_query
    await query.answer()
    
    conn = sqlite3.connect('pechat_shtamp.db')
    cursor = conn.cursor()
    cursor.execute('SELECT id, name, price, description, image, category FROM products WHERE active = 1')
    products = cursor.fetchall()
    conn.close()
    
    if not products:
        await query.message.edit_text("❌ Hozircha mahsulotlar mavjud emas.")
        return
    
    for product in products:
        message = (
            f"📦 {product[1]}\n"
            f"💰 Narxi: {product[2]:,} so'm\n"
            f"📁 Kategoriya: {product[5]}\n"
        )
        
        if product[3]:
            message += f"📝 {product[3]}\n"
        
        # Agar rasm bo'lsa
        if product[4]:
            try:
                await query.message.reply_photo(
                    photo=product[4],
                    caption=message
                )
            except:
                await query.message.reply_text(message + "\n\n🖼 (Rasm yuklanmadi)")
        else:
            await query.message.reply_text(message)
    
    keyboard = [[InlineKeyboardButton("◀️ Ortga", callback_data="back_to_categories_view")]]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await query.message.reply_text("Barcha mahsulotlar ko'rsatildi.", reply_markup=reply_markup)

async def show_category_products_view(update: Update, context: CallbackContext, category: str):
    """Kategoriyadagi mahsulotlarni ko'rsatish"""
    query = update.callback_query
    await query.answer()
    
    conn = sqlite3.connect('pechat_shtamp.db')
    cursor = conn.cursor()
    cursor.execute('SELECT id, name, price, description, image FROM products WHERE category = ? AND active = 1', (category,))
    products = cursor.fetchall()
    conn.close()
    
    if not products:
        await query.message.edit_text(f"❌ '{category}' kategoriyasida mahsulotlar mavjud emas.")
        return
    
    for product in products:
        message = (
            f"📦 {product[1]}\n"
            f"💰 Narxi: {product[2]:,} so'm\n"
            f"📁 Kategoriya: {category}\n"
        )
        
        if product[3]:
            message += f"📝 {product[3]}\n"
        
        # Agar rasm bo'lsa
        if product[4]:
            try:
                await query.message.reply_photo(
                    photo=product[4],
                    caption=message
                )
            except:
                await query.message.reply_text(message + "\n\n🖼 (Rasm yuklanmadi)")
        else:
            await query.message.reply_text(message)
    
    keyboard = [[InlineKeyboardButton("◀️ Ortga", callback_data="back_to_categories_view")]]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await query.message.reply_text(f"📁 {category} kategoriyasidagi barcha mahsulotlar ko'rsatildi.", reply_markup=reply_markup)

# ==================== BUYURTMA BERISH ====================

async def show_categories_for_order(update: Update, context: CallbackContext):
    """Buyurtma berish uchun kategoriyalarni ko'rsatish"""
    conn = sqlite3.connect('pechat_shtamp.db')
    cursor = conn.cursor()
    cursor.execute("SELECT DISTINCT category FROM products WHERE active = 1 AND category IS NOT NULL")
    categories = cursor.fetchall()
    conn.close()
    
    if not categories:
        await update.message.reply_text("❌ Hozircha mahsulotlar mavjud emas.")
        return MAIN_MENU
    
    keyboard = []
    for cat in categories:
        if cat[0]:
            keyboard.append([InlineKeyboardButton(
                f"📁 {cat[0]}", 
                callback_data=f"order_cat_{cat[0]}"
            )])
    
    keyboard.append([InlineKeyboardButton("◀️ Ortga", callback_data="back_to_main")])
    
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text(
        "Buyurtma berish uchun kategoriyani tanlang:", 
        reply_markup=reply_markup
    )
    
    return PRODUCT_SELECTION

async def show_products_in_category(update: Update, context: CallbackContext, category: str):
    """Kategoriyadagi mahsulotlarni ko'rsatish"""
    query = update.callback_query
    await query.answer()
    
    conn = sqlite3.connect('pechat_shtamp.db')
    cursor = conn.cursor()
    cursor.execute('SELECT id, name, price, image FROM products WHERE category = ? AND active = 1', (category,))
    products = cursor.fetchall()
    conn.close()
    
    if not products:
        await query.message.edit_text(f"❌ '{category}' kategoriyasida mahsulotlar mavjud emas.")
        return
    
    for product in products:
        # Rasm bor bo'lsa
        if product[3]:
            try:
                await query.message.reply_photo(
                    photo=product[3],
                    caption=f"📦 {product[1]}\n💰 Narxi: {product[2]:,} so'm",
                    reply_markup=InlineKeyboardMarkup([[
                        InlineKeyboardButton(
                            f"🛒 Tanlash - {product[2]:,} so'm",
                            callback_data=f"select_product_{product[0]}"
                        )
                    ]])
                )
            except:
                # Rasm yuklanmasa, oddiy tugma bilan
                await query.message.reply_text(
                    f"📦 {product[1]}\n💰 Narxi: {product[2]:,} so'm",
                    reply_markup=InlineKeyboardMarkup([[
                        InlineKeyboardButton(
                            f"🛒 Tanlash - {product[2]:,} so'm",
                            callback_data=f"select_product_{product[0]}"
                        )
                    ]])
                )
        else:
            # Rasm yo'q bo'lsa
            await query.message.reply_text(
                f"📦 {product[1]}\n💰 Narxi: {product[2]:,} so'm",
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton(
                        f"🛒 Tanlash - {product[2]:,} so'm",
                        callback_data=f"select_product_{product[0]}"
                    )
                ]])
            )
    
    keyboard = [[InlineKeyboardButton("◀️ Ortga", callback_data="back_to_categories")]]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await query.message.reply_text(f"📁 {category} kategoriyasi:", reply_markup=reply_markup)

async def select_product(update: Update, context: CallbackContext, product_id: int):
    """Mahsulotni tanlash"""
    query = update.callback_query
    await query.answer()
    
    conn = sqlite3.connect('pechat_shtamp.db')
    cursor = conn.cursor()
    cursor.execute('SELECT name, price, image FROM products WHERE id = ?', (product_id,))
    product = cursor.fetchone()
    conn.close()
    
    if not product:
        await query.message.edit_text("❌ Mahsulot topilmadi.")
        return
    
    context.user_data['selected_product'] = {
        'id': product_id,
        'name': product[0],
        'price': product[1],
        'image': product[2]
    }
    
    message = (
        f"✅ Mahsulot tanlandi:\n\n"
        f"📦 Nomi: {product[0]}\n"
        f"💰 Narxi: {product[1]:,} so'm\n\n"
        f"Nechta buyurtma bermoqchisiz?\n"
        f"Raqam kiriting (masalan: 1, 2, 3...):"
    )
    
    await query.message.reply_text(message, reply_markup=ReplyKeyboardMarkup([["◀️ Ortga"]], resize_keyboard=True))
    
    return ORDER_QUANTITY

async def get_order_quantity(update: Update, context: CallbackContext):
    """Buyurtma sonini olish"""
    if update.message.text == "◀️ Ortga":
        return await show_categories_for_order(update, context)
    
    try:
        quantity = int(update.message.text)
        if quantity < 1:
            raise ValueError
    except:
        await update.message.reply_text("❌ Iltimos, to'g'ri son kiriting (1, 2, 3...)")
        return ORDER_QUANTITY
    
    product = context.user_data.get('selected_product')
    if not product:
        await update.message.reply_text("❌ Mahsulot topilmadi. Qaytadan boshlang.")
        return await show_main_menu(update, context)
    
    total_price = product['price'] * quantity
    
    context.user_data['order_quantity'] = quantity
    context.user_data['order_total'] = total_price
    
    # Foydalanuvchi manzilini bazadan olish
    telegram_id = update.effective_user.id
    conn = sqlite3.connect('pechat_shtamp.db')
    cursor = conn.cursor()
    cursor.execute('SELECT address FROM users WHERE telegram_id = ?', (telegram_id,))
    user_address = cursor.fetchone()
    conn.close()
    
    if user_address and user_address[0]:
        # Manzil bor, taklif qilish
        keyboard = [
            [f"✅ Oldingi manzil: {user_address[0]}"],
            ["🔄 Yangi manzil kiritish"],
            ["◀️ Ortga"]
        ]
        reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
        await update.message.reply_text(
            f"📍 Yetkazib berish manzili:\n\n"
            f"Sizning oldingi manzilingiz:\n{user_address[0]}\n\n"
            f"Bu manzilni ishlatmoqchimisiz yoki yangi manzil kiritmoqchimisiz?",
            reply_markup=reply_markup
        )
    else:
        # Manzil yo'q, yangi so'rash
        await update.message.reply_text(
            "📍 Iltimos, yetkazib berish manzilingizni kiriting:\n"
            "Misol: Toshkent shahar, Yunusobod tumani, 5-kvartal, 45-uy",
            reply_markup=ReplyKeyboardMarkup([["◀️ Ortga"]], resize_keyboard=True)
        )
    
    return ORDER_ADDRESS

async def get_order_address(update: Update, context: CallbackContext):
    """Buyurtma manzilini olish"""
    if update.message.text == "◀️ Ortga":
        return await show_categories_for_order(update, context)
    
    text = update.message.text
    
    # Agar oldingi manzil tanlangan bo'lsa
    if text.startswith("✅ Oldingi manzil:"):
        # Manzilni textdan ajratib olish
        address = text.replace("✅ Oldingi manzil:", "").strip()
        context.user_data['order_address'] = address
    elif text == "🔄 Yangi manzil kiritish":
        await update.message.reply_text(
            "📍 Yangi manzilingizni kiriting:\n"
            "Misol: Toshkent shahar, Yunusobod tumani, 5-kvartal, 45-uy",
            reply_markup=ReplyKeyboardMarkup([["◀️ Ortga"]], resize_keyboard=True)
        )
        return ORDER_ADDRESS
    else:
        # Yangi manzil kiritilgan
        address = text.strip()
        if len(address) < 5:
            await update.message.reply_text("❌ Iltimos, to'liq manzil kiriting!")
            return ORDER_ADDRESS
        context.user_data['order_address'] = address
    
    # Buyurtma tafsilotlarini ko'rsatish
    product = context.user_data.get('selected_product')
    quantity = context.user_data.get('order_quantity')
    total_price = context.user_data.get('order_total')
    address = context.user_data.get('order_address')
    
    keyboard = [
        [InlineKeyboardButton("✅ Ha, tasdiqlayman", callback_data="confirm_order")],
        [InlineKeyboardButton("❌ Bekor qilish", callback_data="cancel_order")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    message = (
        f"📋 Buyurtma tafsilotlari:\n\n"
        f"📦 Mahsulot: {product['name']}\n"
        f"💰 Birlik narxi: {product['price']:,} so'm\n"
        f"🔢 Soni: {quantity} ta\n"
        f"💰 Jami summa: {total_price:,} so'm\n"
        f"📍 Manzil: {address}\n\n"
        f"Buyurtmani tasdiqlaysizmi?"
    )
    
    await update.message.reply_text(message, reply_markup=reply_markup)
    
    return ORDER_CONFIRM

async def confirm_order(update: Update, context: CallbackContext):
    """Buyurtmani tasdiqlash"""
    query = update.callback_query
    await query.answer()
    
    telegram_id = update.effective_user.id
    product = context.user_data.get('selected_product')
    quantity = context.user_data.get('order_quantity')
    total_price = context.user_data.get('order_total')
    address = context.user_data.get('order_address')
    
    if not all([telegram_id, product, quantity, total_price, address]):
        await query.message.edit_text("❌ Ma'lumotlar to'liq emas. Qaytadan boshlang.")
        return await show_main_menu(update, context)
    
    # Foydalanuvchi ID sini olish
    conn = sqlite3.connect('pechat_shtamp.db')
    cursor = conn.cursor()
    
    try:
        # Foydalanuvchi ID va telefon raqamini olish
        cursor.execute('SELECT id, phone FROM users WHERE telegram_id = ?', (telegram_id,))
        user = cursor.fetchone()
        
        if not user:
            await query.message.edit_text("❌ Foydalanuvchi topilmadi. /start boshlang.")
            return MAIN_MENU
        
        user_id = user[0]
        user_phone = user[1]
        
        # Buyurtmani saqlash
        cursor.execute('''
            INSERT INTO orders (user_id, product_id, quantity, total_price, status, address, phone)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (user_id, product['id'], quantity, total_price, 'pending', address, user_phone))
        
        order_id = cursor.lastrowid
        
        conn.commit()
        
        await query.message.edit_text(
            f"🎉 Buyurtma muvaffaqiyatli qabul qilindi!\n\n"
            f"🆔 Buyurtma raqami: #{order_id}\n"
            f"📦 Mahsulot: {product['name']}\n"
            f"🔢 Soni: {quantity} ta\n"
            f"💰 Jami summa: {total_price:,} so'm\n"
            f"📍 Manzil: {address}\n"
            f"📞 Telefon: {user_phone}\n\n"
            f"⚡️ Buyurtmangiz 1 kunda tayyor bo'ladi!\n"
            f"📞 Aloqa: 952608886"
        )
        
    except Exception as e:
        await query.message.edit_text(f"❌ Xatolik yuz berdi: {str(e)}")
    finally:
        conn.close()
    
    # Ma'lumotlarni tozalash
    context.user_data.pop('selected_product', None)
    context.user_data.pop('order_quantity', None)
    context.user_data.pop('order_total', None)
    context.user_data.pop('order_address', None)
    
    import asyncio
    await asyncio.sleep(2)
    return await show_main_menu(update, context)

async def cancel_order(update: Update, context: CallbackContext):
    """Buyurtmani bekor qilish"""
    query = update.callback_query
    await query.answer()
    
    # Ma'lumotlarni tozalash
    context.user_data.pop('selected_product', None)
    context.user_data.pop('order_quantity', None)
    context.user_data.pop('order_total', None)
    context.user_data.pop('order_address', None)
    
    await query.message.edit_text("❌ Buyurtma bekor qilindi.")
    import asyncio
    await asyncio.sleep(1)
    return await show_main_menu(update, context)

# ==================== ADMIN PANEL ====================

async def admin_command(update: Update, context: CallbackContext):
    """Admin panelga kirish"""
    await update.message.reply_text(
        "👤 Admin panelga kirish\n"
        "Parolni kiriting:",
        reply_markup=ReplyKeyboardMarkup([["◀️ Ortga"]], resize_keyboard=True)
    )
    return ADMIN_PASSWORD

async def check_admin_password(update: Update, context: CallbackContext):
    """Admin parolini tekshirish"""
    if update.message.text == "◀️ Ortga":
        return await show_main_menu(update, context)
    
    entered_password = update.message.text
    
    # Admin paroli: 123
    if entered_password == "123":
        await update.message.reply_text("✅ Parol to'g'ri! Admin panelga xush kelibsiz.")
        return await show_admin_main_menu(update, context)
    else:
        await update.message.reply_text("❌ Noto'g'ri parol!")
        return await show_main_menu(update, context)

async def show_admin_main_menu(update: Update, context: CallbackContext):
    """Admin asosiy menyusi"""
    keyboard = [
        ["📊 Statistika", "👥 Foydalanuvchilar"],
        ["📦 Buyurtmalar", "➕ Mahsulot qo'shish"],
        ["✏️ Mahsulotlar", "🗑 Mahsulot o'chirish"],
        ["📤 Chiqish"]
    ]
    reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
    await update.message.reply_text(
        "👤 Admin panel:\nKerakli bo'limni tanlang:",
        reply_markup=reply_markup
    )
    return ADMIN_MAIN

async def handle_admin_main(update: Update, context: CallbackContext):
    """Admin panel handlerlari"""
    text = update.message.text
    
    if text == "📊 Statistika":
        return await show_admin_statistics(update, context)
    elif text == "👥 Foydalanuvchilar":
        return await show_admin_users(update, context)
    elif text == "📦 Buyurtmalar":
        return await show_admin_orders(update, context)
    elif text == "➕ Mahsulot qo'shish":
        await update.message.reply_text(
            "Yangi mahsulot qo'shish:\n"
            "Mahsulot nomini kiriting:",
            reply_markup=ReplyKeyboardMarkup([["◀️ Ortga"]], resize_keyboard=True)
        )
        context.user_data['product_data'] = {}
        return ADD_PRODUCT_NAME
    elif text == "✏️ Mahsulotlar":
        return await show_admin_products(update, context)
    elif text == "🗑 Mahsulot o'chirish":
        return await show_delete_products(update, context)
    elif text == "📤 Chiqish":
        await update.message.reply_text("✅ Admin paneldan chiqildi.")
        return await show_main_menu(update, context)
    elif text == "◀️ Ortga":
        return await show_admin_main_menu(update, context)
    
    return ADMIN_MAIN

# ==================== ADMIN FUNKSIYALARI ====================

async def add_product_name(update: Update, context: CallbackContext):
    """Mahsulot nomini olish"""
    if update.message.text == "◀️ Ortga":
        return await show_admin_main_menu(update, context)
    
    name = update.message.text.strip()
    if len(name) < 2:
        await update.message.reply_text("❌ Iltimos, mahsulot nomini kiriting (kamida 2 belgi)")
        return ADD_PRODUCT_NAME
    
    context.user_data['product_data'] = {'name': name}
    await update.message.reply_text("📝 Mahsulot tavsifini kiriting:")
    return ADD_PRODUCT_DESC

async def add_product_desc(update: Update, context: CallbackContext):
    """Mahsulot tavsifini olish"""
    if update.message.text == "◀️ Ortga":
        context.user_data.pop('product_data', None)
        await update.message.reply_text("Mahsulot nomini kiriting:")
        return ADD_PRODUCT_NAME
    
    context.user_data['product_data']['description'] = update.message.text
    await update.message.reply_text("💰 Mahsulot narxini kiriting (so'm):\nMisol: 150000")
    return ADD_PRODUCT_PRICE

async def add_product_price(update: Update, context: CallbackContext):
    """Mahsulot narxini olish"""
    if update.message.text == "◀️ Ortga":
        context.user_data['product_data'].pop('description', None)
        await update.message.reply_text("Mahsulot tavsifini kiriting:")
        return ADD_PRODUCT_DESC
    
    try:
        price = float(update.message.text.replace(',', '.').replace(' ', ''))
        if price <= 0:
            raise ValueError
        context.user_data['product_data']['price'] = price
    except:
        await update.message.reply_text("❌ Iltimos, to'g'ri narx kiriting! (Masalan: 150000)")
        return ADD_PRODUCT_PRICE
    
    await update.message.reply_text("📁 Mahsulot kategoriyasini kiriting:\nMasalan: Pechat, Shtamp, Etiketka")
    return ADD_PRODUCT_CATEGORY

async def add_product_category(update: Update, context: CallbackContext):
    """Mahsulot kategoriyasini olish"""
    if update.message.text == "◀️ Ortga":
        context.user_data['product_data'].pop('price', None)
        await update.message.reply_text("Mahsulot narxini kiriting (so'm):")
        return ADD_PRODUCT_PRICE
    
    category = update.message.text.strip()
    if not category:
        await update.message.reply_text("❌ Iltimos, kategoriya kiriting!")
        return ADD_PRODUCT_CATEGORY
    
    context.user_data['product_data']['category'] = category
    
    await update.message.reply_text(
        "🖼 Mahsulot rasmini yuboring (majburiy emas):\n"
        "Rasm yubormasangiz, 'Davom etish' tugmasini bosing.",
        reply_markup=ReplyKeyboardMarkup([["Davom etish", "◀️ Ortga"]], resize_keyboard=True)
    )
    
    return ADD_PRODUCT_IMAGE

async def add_product_image(update: Update, context: CallbackContext):
    """Mahsulot rasmini olish"""
    if update.message.text == "◀️ Ortga":
        context.user_data['product_data'].pop('category', None)
        await update.message.reply_text("Mahsulot kategoriyasini kiriting:")
        return ADD_PRODUCT_CATEGORY
    
    product_data = context.user_data.get('product_data', {})
    
    if update.message.photo:
        photo = update.message.photo[-1]
        product_data['image'] = photo.file_id
    elif update.message.text == "Davom etish":
        product_data['image'] = None
    else:
        await update.message.reply_text("❌ Iltimos, rasm yuboring yoki 'Davom etish' tugmasini bosing.")
        return ADD_PRODUCT_IMAGE
    
    # Ma'lumotlarni saqlash
    conn = sqlite3.connect('pechat_shtamp.db')
    cursor = conn.cursor()
    
    try:
        cursor.execute('''
            INSERT INTO products (name, description, price, image, category)
            VALUES (?, ?, ?, ?, ?)
        ''', (
            product_data['name'],
            product_data['description'],
            product_data['price'],
            product_data.get('image'),
            product_data['category']
        ))
        
        conn.commit()
        
        message = (
            f"✅ Mahsulot muvaffaqiyatli qo'shildi!\n\n"
            f"📦 Nomi: {product_data['name']}\n"
            f"💰 Narxi: {product_data['price']:,} so'm\n"
            f"📁 Kategoriya: {product_data['category']}\n"
        )
        
        await update.message.reply_text(
            message,
            reply_markup=ReplyKeyboardMarkup([["🏠 Asosiy menyu"]], resize_keyboard=True)
        )
        
    except Exception as e:
        await update.message.reply_text(f"❌ Xatolik: {str(e)}")
    finally:
        conn.close()
    
    context.user_data.pop('product_data', None)
    return await show_main_menu(update, context)

async def show_admin_statistics(update: Update, context: CallbackContext):
    """Admin statistika"""
    conn = sqlite3.connect('pechat_shtamp.db')
    cursor = conn.cursor()
    
    cursor.execute('SELECT COUNT(*) FROM users')
    users_count = cursor.fetchone()[0]
    
    cursor.execute('SELECT COUNT(*) FROM products WHERE active = 1')
    products_count = cursor.fetchone()[0]
    
    cursor.execute('SELECT COUNT(*) FROM orders')
    orders_count = cursor.fetchone()[0]
    
    cursor.execute('SELECT SUM(total_price) FROM orders WHERE status = "delivered"')
    total_income = cursor.fetchone()[0] or 0
    
    conn.close()
    
    message = (
        f"📊 Bot statistikasi:\n\n"
        f"👥 Foydalanuvchilar: {users_count} ta\n"
        f"📦 Mahsulotlar: {products_count} ta\n"
        f"🛒 Jami buyurtmalar: {orders_count} ta\n"
        f"💰 Jami daromad: {total_income:,} so'm\n"
        f"\n🕒 Hisobot vaqti: {datetime.now().strftime('%Y-%m-%d %H:%M')}"
    )
    
    await update.message.reply_text(message)
    return ADMIN_MAIN

async def show_admin_users(update: Update, context: CallbackContext):
    """Admin foydalanuvchilar"""
    conn = sqlite3.connect('pechat_shtamp.db')
    cursor = conn.cursor()
    cursor.execute('SELECT id, name, phone, region, address FROM users ORDER BY id DESC LIMIT 10')
    users = cursor.fetchall()
    conn.close()
    
    if not users:
        await update.message.reply_text("❌ Hozircha foydalanuvchilar yo'q.")
        return ADMIN_MAIN
    
    message = "👥 Foydalanuvchilar:\n\n"
    
    for user in users:
        message += f"🆔 ID: {user[0]}\n"
        message += f"👤 Ism: {user[1]}\n"
        message += f"📱 Telefon: {user[2]}\n"
        message += f"📍 Viloyat: {user[3]}\n"
        message += f"🏠 Manzil: {user[4][:50]}...\n"
        message += "─" * 30 + "\n"
    
    await update.message.reply_text(message)
    return ADMIN_MAIN

async def show_admin_orders(update: Update, context: CallbackContext):
    """Admin buyurtmalar"""
    conn = sqlite3.connect('pechat_shtamp.db')
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT o.id, u.name, p.name, o.quantity, o.total_price, o.status, o.address, o.phone
        FROM orders o
        JOIN users u ON o.user_id = u.id
        JOIN products p ON o.product_id = p.id
        ORDER BY o.id DESC
        LIMIT 10
    ''')
    
    orders = cursor.fetchall()
    conn.close()
    
    if not orders:
        await update.message.reply_text("❌ Hozircha buyurtmalar yo'q.")
        return ADMIN_MAIN
    
    message = "📦 Buyurtmalar:\n\n"
    
    for order in orders:
        message += f"📝 Buyurtma #{order[0]}\n"
        message += f"👤 Mijoz: {order[1]}\n"
        message += f"📦 Mahsulot: {order[2]}\n"
        message += f"🔢 Soni: {order[3]} ta\n"
        message += f"💰 Jami: {order[4]:,} so'm\n"
        message += f"📊 Holati: {order[5]}\n"
        message += f"📍 Manzil: {order[6][:50]}...\n"
        message += f"📞 Telefon: {order[7]}\n"
        message += "─" * 30 + "\n"
    
    await update.message.reply_text(message)
    return ADMIN_MAIN

async def show_admin_products(update: Update, context: CallbackContext):
    """Admin mahsulotlar"""
    conn = sqlite3.connect('pechat_shtamp.db')
    cursor = conn.cursor()
    cursor.execute('SELECT id, name, price, category FROM products WHERE active = 1 ORDER BY id DESC')
    products = cursor.fetchall()
    conn.close()
    
    if not products:
        await update.message.reply_text("❌ Hozircha mahsulotlar yo'q.")
        return ADMIN_MAIN
    
    message = "📦 Mahsulotlar:\n\n"
    
    for product in products:
        message += f"🆔 ID: {product[0]}\n"
        message += f"📦 Nomi: {product[1]}\n"
        message += f"💰 Narxi: {product[2]:,} so'm\n"
        message += f"📁 Kategoriya: {product[3]}\n"
        message += "─" * 30 + "\n"
    
    await update.message.reply_text(message)
    return ADMIN_MAIN

async def show_delete_products(update: Update, context: CallbackContext):
    """Mahsulot o'chirish"""
    conn = sqlite3.connect('pechat_shtamp.db')
    cursor = conn.cursor()
    cursor.execute('SELECT id, name, price FROM products WHERE active = 1 ORDER BY id DESC')
    products = cursor.fetchall()
    conn.close()
    
    if not products:
        await update.message.reply_text("❌ O'chirish uchun mahsulotlar yo'q.")
        return ADMIN_MAIN
    
    message = "🗑 O'chirish uchun mahsulotlar:\n\n"
    
    for product in products:
        message += f"🆔 ID: {product[0]}\n"
        message += f"📦 Nomi: {product[1]}\n"
        message += f"💰 Narxi: {product[2]:,} so'm\n"
        message += "─" * 30 + "\n"
    
    message += "\nO'chirish uchun admin bilan bog'laning: 952608886"
    
    await update.message.reply_text(message)
    return ADMIN_MAIN

async def show_prices(update: Update, context: CallbackContext):
    """Narxlar"""
    conn = sqlite3.connect('pechat_shtamp.db')
    cursor = conn.cursor()
    cursor.execute('''
        SELECT category, MIN(price), MAX(price), AVG(price), COUNT(*)
        FROM products 
        WHERE active = 1 AND category IS NOT NULL
        GROUP BY category
    ''')
    categories = cursor.fetchall()
    conn.close()
    
    message = "💰 Mahsulot narxlari:\n\n"
    
    if categories:
        for cat in categories:
            message += f"📁 {cat[0]}:\n"
            message += f"   🏷 Eng arzon: {cat[1]:,} so'm\n"
            message += f"   💎 Eng qimmat: {cat[2]:,} so'm\n"
            message += f"   ⚖️ O'rtacha: {cat[3]:,.0f} so'm\n"
            message += f"   📊 Mahsulotlar: {cat[4]} ta\n"
            message += "─" * 30 + "\n"
    else:
        message += "Hozircha narxlar mavjud emas."
    
    await update.message.reply_text(message)
    return MAIN_MENU

async def show_my_orders(update: Update, context: CallbackContext):
    """Foydalanuvchi buyurtmalari"""
    telegram_id = update.effective_user.id
    
    conn = sqlite3.connect('pechat_shtamp.db')
    cursor = conn.cursor()
    
    cursor.execute('SELECT id FROM users WHERE telegram_id = ?', (telegram_id,))
    user = cursor.fetchone()
    
    if not user:
        await update.message.reply_text("❌ Siz ro'yxatdan o'tmagansiz.")
        return MAIN_MENU
    
    user_id = user[0]
    
    cursor.execute('''
        SELECT o.id, p.name, o.quantity, o.total_price, o.status, o.order_date
        FROM orders o
        JOIN products p ON o.product_id = p.id
        WHERE o.user_id = ?
        ORDER BY o.id DESC
    ''', (user_id,))
    
    orders = cursor.fetchall()
    conn.close()
    
    if not orders:
        await update.message.reply_text("📭 Sizda hali buyurtmalar mavjud emas.")
        return MAIN_MENU
    
    message = "📦 Sizning buyurtmalaringiz:\n\n"
    
    for order in orders:
        message += f"📝 Buyurtma #{order[0]}\n"
        message += f"📦 Mahsulot: {order[1]}\n"
        message += f"🔢 Soni: {order[2]} ta\n"
        message += f"💰 Jami: {order[3]:,} so'm\n"
        message += f"📊 Holati: {order[4]}\n"
        message += f"📅 Sana: {order[5][:10]}\n"
        message += "─" * 30 + "\n"
    
    await update.message.reply_text(message)
    return MAIN_MENU

# ==================== CALLBACK QUERY HANDLER ====================

async def handle_callback_query(update: Update, context: CallbackContext):
    """Callback query handler"""
    query = update.callback_query
    await query.answer()
    
    data = query.data
    
    if data == "back_to_main":
        await query.message.delete()
        return await show_main_menu(update, context)
    
    elif data == "admin_back":
        await query.message.delete()
        return await show_admin_main_menu(update, context)
    
    elif data == "back_to_categories":
        await query.message.delete()
        return await show_categories_for_order(update, context)
    
    elif data == "back_to_categories_view":
        await query.message.delete()
        return await show_categories_for_viewing(update, context)
    
    elif data.startswith("order_cat_"):
        category = data[10:]
        await show_products_in_category(update, context, category)
    
    elif data.startswith("view_cat_"):
        category = data[9:]
        await show_category_products_view(update, context, category)
    
    elif data == "view_all_products":
        await show_all_products_view(update, context)
    
    elif data.startswith("select_product_"):
        product_id = int(data[15:])
        await select_product(update, context, product_id)
    
    elif data == "confirm_order":
        await confirm_order(update, context)
    
    elif data == "cancel_order":
        await cancel_order(update, context)

# ==================== ASOSIY FUNKSIYA ====================

def main():
    """Asosiy funksiya"""
    # Ma'lumotlar bazasini ishga tushirish
    init_db()
    print("✅ Ma'lumotlar bazasi yaratildi/yuklandi...")
    
    # Bot tokeni
    TOKEN = "8281122257:AAE1bX85FBNCzs5B05j6LjOkvs9ESfFwAFM"
    
    # Application yaratish
    application = Application.builder().token(TOKEN).build()
    
    # Conversation handler
    conv_handler = ConversationHandler(
        entry_points=[CommandHandler('start', start)],
        states={
            PHONE: [MessageHandler(filters.CONTACT | filters.TEXT & ~filters.COMMAND, get_contact)],
            NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_name)],
            GENDER: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_gender)],
            BIRTH_DATE: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_birth_date)],
            REGION: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_region)],
            ADDRESS: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_address)],
            MAIN_MENU: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, handle_main_menu)
            ],
            ADMIN_PASSWORD: [MessageHandler(filters.TEXT & ~filters.COMMAND, check_admin_password)],
            ADMIN_MAIN: [MessageHandler(filters.TEXT & ~filters.COMMAND, handle_admin_main)],
            ADD_PRODUCT_NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, add_product_name)],
            ADD_PRODUCT_DESC: [MessageHandler(filters.TEXT & ~filters.COMMAND, add_product_desc)],
            ADD_PRODUCT_PRICE: [MessageHandler(filters.TEXT & ~filters.COMMAND, add_product_price)],
            ADD_PRODUCT_CATEGORY: [MessageHandler(filters.TEXT & ~filters.COMMAND, add_product_category)],
            ADD_PRODUCT_IMAGE: [MessageHandler(filters.TEXT | filters.PHOTO, add_product_image)],
            PRODUCT_SELECTION: [
                CallbackQueryHandler(handle_callback_query, pattern='^order_cat_'),
                CallbackQueryHandler(handle_callback_query, pattern='^select_product_'),
                CallbackQueryHandler(handle_callback_query, pattern='^back_to_')
            ],
            ORDER_QUANTITY: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_order_quantity)],
            ORDER_ADDRESS: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_order_address)],
            ORDER_CONFIRM: [
                CallbackQueryHandler(handle_callback_query, pattern='^confirm_order$'),
                CallbackQueryHandler(handle_callback_query, pattern='^cancel_order$')
            ],
        },
        fallbacks=[CommandHandler('start', start)],
        allow_reentry=True
    )
    
    # Callback query handler
    application.add_handler(CallbackQueryHandler(handle_callback_query))
    
    # /admin komandasi
    application.add_handler(CommandHandler('admin', admin_command))
    
    # Conversation handlerni qo'shish
    application.add_handler(conv_handler)
    
    # Logging
    logging.basicConfig(
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        level=logging.INFO
    )
    
    # Botni ishga tushurish
    print("🤖 Bot ishga tushdi...")
    print("🔗 Admin panel paroli: 123")
    print("📞 Murojat: 952608886")
    print("⚡️ 1 kunda tayyor!")
    
    application.run_polling()

if __name__ == '__main__':
    main()