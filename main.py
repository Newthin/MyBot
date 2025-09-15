import telebot
import re
from supabase import create_client, Client
from rapidfuzz import process, fuzz  # For fuzzy string matching

# --- Telegram Bot Token ---
BOT_TOKEN = "8397535022:AAF34tkldOpUnr9WUsfnto1YPQQQelAcQ1k"
bot = telebot.TeleBot(BOT_TOKEN, parse_mode="Markdown")

# --- Supabase Config ---
SUPABASE_URL = "https://nplytbrwcykoophyhzio.supabase.co"
SUPABASE_KEY = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6Im5wbHl0YnJ3Y3lrb29waHloemlvIiwicm9sZSI6ImFub24iLCJpYXQiOjE3NTc4MzI5NTEsImV4cCI6MjA3MzQwODk1MX0.eBtwuXfatwxjQZi9INUDXWJqcbRuFYfvf61PG-xcNFw"
supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

# Predefined lecturer names for fuzzy matching
LECTURER_NAMES = [
    'Ing Dr. Iddrisu Danlard', 'Dr. Adu Ansere James', 'Dr. Bonsu Kusi Ankrah', 
    'Dr. Appiah Albert', 'Engr Dr. Kyeremeh Frimpong', 'Mr. Oteng James', 'Mr. Nanjo Joseph W',
    'Mr. Asamoah-Asare Joseph', 'Mr. Samuel Yaw Jonas', 'Mr. Osei Appiah Marvin',
    'Mr. Addison-Nyamekye Michael', 'Mr. Tawiah Mattew', 'Mr. Kyereh Alexander',
    'Mr. Gyimah Kopri', 'Mr. Rexford Yeboah', 'Mr. Frank Effah', 'Mr. Owusu Ansah'
]

# --- Helper: escape markdown ---
def escape_md(text: str) -> str:
    chars = r"_*[]()~`>#+-=|{}.!"
    for ch in chars:
        text = text.replace(ch, "\\" + ch)
    return text

# --- Check if message is a greeting ---
def is_greeting(msg: str):
    text = msg.lower().strip()
    greetings = [
        'hi', 'hello', 'hey', 'hola', 'yo', 'sup', 'what\'s up',
        'good morning', 'good afternoon', 'good evening', 'good day',
        'morning', 'afternoon', 'evening',
        'howdy', 'greetings', 'salutations', 'hi there', 'hello there'
    ]
    
    # Check for exact matches
    if text in greetings:
        return True
    
    # Check for greetings with name/bot mention
    greeting_patterns = [
        r'^(hi|hello|hey|greetings|good morning|good afternoon|good evening)\s+(bot|there|chatbot|assistant|eee)',
        r'^(hi|hello|hey|greetings|good morning|good afternoon|good evening)$'
    ]
    
    for pattern in greeting_patterns:
        if re.search(pattern, text, re.IGNORECASE):
            return True
    
    return False

# --- Intent detection ---
def detect_intent(msg: str):
    text = msg.lower()
    
    # Check for greetings first
    if is_greeting(text):
        return {"is_greeting": True}
    
    is_about_lecturer = (
        re.search(r"(who|which|what).*(teach|lectur|professor|instructor)", text) or
        "who teach" in text or
        "who's teach" in text
    )

    is_courses_for_lecturer = (
        re.search(r"(what|which).*(course|teach).*(teach|by|for)", text) or
        re.search(r"(course|teach).*(what|which)", text) or
        "courses taught by" in text
    )

    is_courses_for_year = (
        re.search(r"(course|subject).*(btech|year|level)", text) or
        re.search(r"(btech|year|level).*(course|subject)", text) or
        re.search(r'btech\s*[1-4]', text) or
        re.search(r'year\s*[1-4]', text)
    )

    # Check if the user is asking for materials
    slide_keywords = ['slide', 'pdf', 'material', 'note', 'document', 'file', 'download', 'book', 'textbook', 'tutorial', 'assignment', 'lecture', 'resource', 'past questions']
    is_materials = any(re.search(r'\b' + kw + r'\b', text) for kw in slide_keywords)
    
    request_phrases = ['i need', 'get me', 'i want', 'give me', 'send me', 'provide me', 'can i get', 'where can i find']
    for phrase in request_phrases:
        if phrase in text:
            is_materials = True
            break

    return {
        "is_greeting": False,
        "about_lecturer": is_about_lecturer,
        "courses_for_lecturer": is_courses_for_lecturer,
        "courses_for_year": is_courses_for_year,
        "materials": is_materials
    }

# --- Get lecturer info by course code ---
def get_lecturer_by_course(course_code):
    # Check all lecturer course tables for this course
    tables = [
        "lecturer_courses_one_semester_one",
        "lecturer_courses_one_semester_two",
        "lecturer_courses_two_semester_one",
        "lecturer_courses_two_semester_two",
        "lecturer_courses_thtree_semester_one",
        "lecturer_courses_three_semester_two",
        "lecturer_courses_four_semester_one",
        "lecturer_courses_four_semester_two"
    ]
    
    for table in tables:
        try:
            response = supabase.table(table).select("*").ilike("course_code", f"%{course_code}%").execute()
            if response.data:
                return response.data[0]
        except:
            continue
    
    return None

# --- Get courses by lecturer name ---
def get_courses_by_lecturer(lecturer_name):
    courses = []
    tables = [
        "lecturer_courses_one_semester_one",
        "lecturer_courses_one_semester_two",
        "lecturer_courses_two_semester_one",
        "lecturer_courses_two_semester_two",
        "lecturer_courses_thtree_semester_one",
        "lecturer_courses_three_semester_two",
        "lecturer_courses_four_semester_one",
        "lecturer_courses_four_semester_two"
    ]
    
    for table in tables:
        try:
            response = supabase.table(table).select("*").ilike("lecturer_name", f"%{lecturer_name}%").execute()
            if response.data:
                courses.extend(response.data)
        except:
            continue
    
    return courses

# --- Get lecturer contact info ---
def get_lecturer_contact_info(lecturer_name):
    try:
        response = supabase.table("lecturers").select("*").ilike("name", f"%{lecturer_name}%").execute()
        if response.data:
            return response.data[0]
    except:
        pass
    return None

# --- Get course info by name or partial name ---
def get_course_by_name(course_name):
    # Search all btech tables for course name
    tables = ["btech1", "btech2", "btech3", "btech4"]
    
    for table in tables:
        try:
            response = supabase.table(table).select("*").ilike("course_title", f"%{course_name}%").execute()
            if response.data:
                return response.data[0]
        except Exception as e:
            print(f"Error searching table {table}: {e}")
            continue
    
    return None

# --- Fuzzy match lecturer name ---
def fuzzy_match_lecturer(name):
    if not name or len(name) < 3:
        return None
        
    # Use rapidfuzz for fuzzy matching
    result = process.extractOne(name, LECTURER_NAMES, scorer=fuzz.WRatio)
    if result and result[1] > 70:  # 70% similarity threshold
        return result[0]
    return None

# --- Extract course name from query ---
def extract_course_name(query):
    # Remove common question words and phrases
    patterns_to_remove = [
        r'\b(who|what|which|teaches|teach|lecturer|professor|instructor|does|do|is|the|a|an|course|courses)\b',
        r'\bwho\'s\b', r'\bwhat\'s\b', r'\bfor\b', r'\babout\b'
    ]
    
    for pattern in patterns_to_remove:
        query = re.sub(pattern, '', query, flags=re.IGNORECASE)
    
    query = re.sub(r'\s+', ' ', query).strip()
    query = re.sub(r'^\s*(for|about|regarding|on)\s+', '', query, flags=re.IGNORECASE)
    
    return query

# --- Extract lecturer name from query ---
def extract_lecturer_name(query):
    # Remove common question words and phrases
    patterns_to_remove = [
        r'\b(what|which|course|courses|does|do|teach|teaches|by|for|dr|prof|mr|mrs|ms|ing)\b\.?',
        r'\s+'
    ]

    for pattern in patterns_to_remove:
        query = re.sub(pattern, ' ', query, flags=re.IGNORECASE)

    query = re.sub(r'\s+', ' ', query).strip()
    return query

# --- Handlers ---
@bot.message_handler(commands=["start"])
def welcome(message):
    bot.reply_to(
        message,
        "Hi 👋. Ask me things like:\n"
        "• Who teaches EMAT 101?\n"
        "• What courses does Dr. James teach?\n"
        "• Courses for Btech 2\n"
        "• Slides for BTEE 205"
    )

@bot.message_handler(func=lambda m: True)
def handle_query(message):
    text = message.text.strip()
    intent = detect_intent(text)

    # Handle greetings
    if intent["is_greeting"]:
        reply = (
            "👋 Hello! Welcome to the EEE Department Bot! 🤖\n\n"
            "I can help you with:\n"
            "• Finding who teaches a specific course\n"
            "• Discovering courses taught by a lecturer\n"
            "• Viewing courses for each Btech year\n"
            "• Accessing learning materials\n\n"
            "Try asking me something like:\n"
            "• \"Who teaches EMAT 101?\"\n"
            "• \"What courses does Dr. Appiah teach?\"\n"
            "• \"Courses for Btech 2\"\n"
            "• \"I need slides for BTEE 205\"\n\n"
            "How can I assist you today? 😊"
        )
        bot.reply_to(message, reply)
        return

    reply = "I'm sorry, I didn't understand. Try asking:\n• 'Who teaches [course code/name]?'\n• 'What courses does [lecturer name] teach?'\n• 'What are the courses for Btech [year]?'\n• 'Get slides for [course code]'"

    # Who teaches a course?
    if intent["about_lecturer"]:
        # Try to extract a course code first
        match = re.search(r'[a-z]{2,4}\s?\d{3,4}', text, re.I)
        course_code = match.group(0).upper().replace(" ", "") if match else None
        
        if course_code:
            # Format course code with space (e.g., "EMAT101" -> "EMAT 101")
            course_code_formatted = re.sub(r'([a-z]{2,4})(\d{3,4})', r'\1 \2', course_code, flags=re.I)
            course_info = get_lecturer_by_course(course_code_formatted)
            
            if course_info:
                lecturer_name = course_info.get('lecturer_name', 'Unknown')
                lecturer_info = get_lecturer_contact_info(lecturer_name)
                
                email = lecturer_info.get('email', 'N/A') if lecturer_info else 'N/A'
                contact = lecturer_info.get('contact', 'N/A') if lecturer_info else 'N/A'
                course_title = course_info.get('course_title', 'Unknown Course')
                
                reply = (
                    f"📚 *{course_code_formatted} - {course_title}*\n"
                    f"👨‍🏫 Lecturer: {lecturer_name}\n"
                    f"📧 {email}\n"
                    f"📞 {contact}"
                )
            else:
                reply = f"Couldn't find a lecturer for {course_code_formatted}."
        else:
            # If no course code found, try to extract course name
            course_name = extract_course_name(text)
            if course_name and len(course_name) > 3:
                course_info = get_course_by_name(course_name)
                if course_info:
                    course_code = course_info.get('course_code', 'Unknown')
                    course_title = course_info.get('course_title', 'Unknown')
                    
                    # Now find the lecturer for this course
                    lecturer_info = get_lecturer_by_course(course_code)
                    if lecturer_info:
                        lecturer_name = lecturer_info.get('lecturer_name', 'Unknown')
                        lecturer_contact = get_lecturer_contact_info(lecturer_name)
                        
                        email = lecturer_contact.get('email', 'N/A') if lecturer_contact else 'N/A'
                        contact = lecturer_contact.get('contact', 'N/A') if lecturer_contact else 'N/A'
                        
                        reply = (
                            f"📚 *{course_code} - {course_title}*\n"
                            f"👨‍🏫 Lecturer: {lecturer_name}\n"
                            f"📧 {email}\n"
                            f"📞 {contact}"
                        )
                    else:
                        reply = f"I found the course '{course_title}' but couldn't find who teaches it."
                else:
                    reply = f"I couldn't find any course matching '{course_name}'."

    # What courses does a lecturer teach?
    elif intent["courses_for_lecturer"]:
        # Extract lecturer name from query
        lecturer_name = extract_lecturer_name(text)
        
        if lecturer_name and len(lecturer_name) > 3:
            # Try fuzzy matching with known lecturer names
            matched_lecturer = fuzzy_match_lecturer(lecturer_name)
            lecturer_name = matched_lecturer if matched_lecturer else lecturer_name
            
            courses = get_courses_by_lecturer(lecturer_name)
            if courses:
                course_list = []
                for course in courses:
                    course_code = course.get('course_code', 'Unknown')
                    course_title = course.get('course_title', 'Unknown')
                    course_list.append(f"{course_code} - {course_title}")
                
                # Remove duplicates
                course_list = list(dict.fromkeys(course_list))
                
                reply = f"📚 Courses taught by {lecturer_name.title()}:\n• " + "\n• ".join(course_list)
            else:
                reply = f"No courses found for {lecturer_name.title()}."
        else:
            reply = "Please specify a lecturer name."

    # Courses for a Btech year
    elif intent["courses_for_year"]:
        match = re.search(r'(btech|year)\s*([1-4])', text, re.I)
        if match:
            year = match.group(2)
            try:
                response = supabase.table(f"btech{year}").select("*").execute()
                if response.data:
                    reply = f"📚 Courses for Btech {year}:\n"
                    for r in response.data:
                        course_code = r.get('course_code', 'Unknown')
                        course_title = r.get('course_title', 'Unknown')
                        semester = r.get('semester', 'Unknown')
                        reply += f"• {course_code} - {course_title} ({semester})\n"
                else:
                    reply = f"No courses found for Btech {year}."
            except Exception as e:
                reply = f"Error retrieving courses for Btech {year}: {str(e)}"

    # Learning materials
    elif intent["materials"]:
        # Try to extract course code
        match = re.search(r'[a-z]{2,4}\s?\d{3,4}', text, re.I)
        course_code = match.group(0).upper().replace(" ", "") if match else None
        
        # Try to extract year
        year_match = re.search(r'(btech|year)\s*([1-4])', text, re.I)
        year = year_match.group(2) if year_match else None
        
        login_url = "https://stueeedept.gt.tc/login.php"
        
        if course_code:
            course_code_formatted = re.sub(r'([a-z]{2,4})(\d{3,4})', r'\1 \2', course_code, flags=re.I)
            reply = (
                f"📚 *Materials Request for {course_code_formatted}*\n\n"
                f"All learning materials for *{course_code_formatted}* are available on our LMS.\n\n"
                f"🔐 *Please login to access materials:*\n"
                f"[Login Here]({login_url})\n\n"
                f"📍 *After login, you can:*\n"
                f"• Download slides, PDFs, and videos\n"
                f"• Access tutorial sheets and assignments\n"
                f"• Find course-specific resources\n\n"
                f"💡 *Need help?* Contact your course lecturer or department administration."
            )
        elif year:
            reply = (
                f"📚 *Materials Request for Btech {year}*\n\n"
                f"All learning materials for *Btech {year}* are available on our LMS.\n\n"
                f"🔐 *Please login to access materials:*\n"
                f"[Login Here]({login_url})\n\n"
                f"📍 *After login, you can:*\n"
                f"• Browse materials by course\n"
                f"• Download slides, PDFs, and videos\n"
                f"• Access all year-specific resources\n\n"
                f"💡 *Need help?* Contact your year coordinator or department administration."
            )
        else:
            reply = (
                f"📚 *Learning Materials Access*\n\n"
                f"All learning materials are available on our LMS.\n\n"
                f"🔐 *Please login to access materials:*\n"
                f"[Login Here]({login_url})\n\n"
                f"📍 *After login, you can:*\n"
                f"• Browse materials by course and year\n"
                f"• Download slides, PDFs, videos, and books\n"
                f"• Access tutorial sheets and assignments\n\n"
                f"💡 *To find specific materials, try:*\n"
                f"\"I need slides for BTEE 205\"\n"
                f"\"PDF for Digital Electronics\"\n"
                f"\"Materials for Btech 2\"\n\n"
                f"🆘 *Need help?* Contact department administration."
            )

    bot.reply_to(message, reply)

print("🤖 Bot running...")
bot.infinity_polling()