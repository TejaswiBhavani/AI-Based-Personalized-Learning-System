from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS
import os
from dotenv import load_dotenv

load_dotenv()

from auth import init_auth, signed_in_user
from modules.learner_profile import LearnerProfile
from modules.knowledge_graph import KnowledgeGraph
from modules.study_plan_generator import StudyPlanGenerator
from modules.interaction_logger import InteractionLogger
from modules.affective_analyzer import AffectiveAnalyzer
from modules.intervention_engine import InterventionEngine

from models import db, User, Interaction, EmotionalFeedback
from sqlalchemy.exc import IntegrityError

app = Flask(__name__)
# Comma-separated list; the hosted app serves the frontend itself and needs no CORS.
CORS(app, origins=[o.strip() for o in os.getenv('ALLOWED_ORIGINS', '*').split(',')])
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # PDF uploads
init_auth(app)

@app.route('/api/health', methods=['GET'])
def health_check():
    return jsonify({'status': 'ok'})

app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'your_secret_key_here')
# PostgreSQL Connection (override with DATABASE_URL, e.g. sqlite:///local.db)
database_url = os.getenv(
    'DATABASE_URL', 'postgresql://postgres:root123@localhost:5433/ai_learning_system')
# Some hosts still hand out the postgres:// scheme, which SQLAlchemy rejects.
if database_url.startswith('postgres://'):
    database_url = database_url.replace('postgres://', 'postgresql://', 1)
app.config['SQLALCHEMY_DATABASE_URI'] = database_url
app.config['SQLALCHEMY_ENGINE_OPTIONS'] = {'pool_pre_ping': True}
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db.init_app(app)

# Create tables within app context
with app.app_context():
    db.create_all()

def get_current_learner():
    """Profile of the signed-in learner, or the guest profile when auth is off.

    Creates the profile on first use, so accounts that already exist in
    Firebase also work against a new, empty database.
    """
    claims = signed_in_user()
    if not claims:
        return get_default_user()
    uid = claims['sub']
    learner = lp_manager.get_learner(uid)
    if learner:
        return learner
    placeholder = f'{uid}@users.invalid'
    email = claims.get('email') or placeholder
    # The placeholder covers an email that another profile already holds.
    for candidate in (email, placeholder):
        try:
            lp_manager.create_learner({
                'id': uid,
                'name': claims.get('name') or email.split('@')[0],
                'email': candidate,
            })
        except IntegrityError:
            db.session.rollback()
        learner = lp_manager.get_learner(uid)  # ours, or from a parallel request
        if learner:
            return learner
    raise RuntimeError('Could not create the learner profile')

# Shared profile for local use without sign-in
def get_default_user():
    # 1. Try fetching by ID
    user = lp_manager.get_learner("guest_user")
    if user:
        return user

    # 2. Try fetching by Email (in case it exists with a different ID)
    user = lp_manager.get_learner_by_email("guest@example.com")
    if user:
        return user

    # 3. Create if doesn't exist
    try:
        return lp_manager.create_learner({
            "id": "guest_user", 
            "name": "Guest", 
            "email": "guest@example.com", 
            "password": "guest"
        })
    except Exception as e:
        print(f"Error creating guest user: {e}")
        return None

from modules.ai_tutor import AITutor
from modules.assistant import AIAssistant
from modules.progress_manager import ProgressManager

# Initialize Modules
# We pass 'db' to LearnerProfile to use models
lp_manager = LearnerProfile(db)
interaction_logger = InteractionLogger(lp_manager)
affective_analyzer = AffectiveAnalyzer()
intervention_engine = InterventionEngine()
ai_tutor = AITutor(api_key=os.getenv("GEMINI_API_KEY"))
assistant = AIAssistant(api_key=os.getenv("GEMINI_API_KEY"))
progress_manager = ProgressManager(lp_manager)

# Create default guest user on startup
with app.app_context():
    try:
        get_default_user()
    except Exception as e:
        print(f"Guest user setup warning: {e}")

@app.route('/api/tutor/content', methods=['POST'])
def get_tutor_content():
    current_user = get_current_learner()
    data = request.json
    topic = data.get('topic')
    level = data.get('level', 1)

    if not topic:
        return jsonify({'message': 'Topic is required'}), 400

    learning_style = current_user.get('preferred_style', 'visual')

    # ── Compute C(u) Complexity Score (Eq. 1) ──────────────────────────────
    interaction_log = current_user.get('interaction_log', [])
    success_rate = lp_manager.get_success_rate(interaction_log)
    age = current_user.get('age', 25)
    complexity_score = lp_manager.compute_complexity_score(age, success_rate)
    print(f"DEBUG: C(u)={complexity_score} (age={age}, Es={success_rate:.2f}) for topic '{topic}'")

    # ── RAG: Load knowledge graph nodes for the user's current domain ───────
    graph_nodes = None
    try:
        kg = KnowledgeGraph(current_user.get('current_domain', 'Programming Basics'))
        graph_nodes = kg.nodes_data  # dict of {node_id: node_data}
    except Exception as e:
        print(f"DEBUG: RAG graph load failed (non-fatal): {e}")

    print(f"DEBUG: Calling ai_tutor for topic '{topic}' with C(u)={complexity_score}, style='{learning_style}'")
    try:
        content_text, error = ai_tutor.generate_content(
            topic,
            level=level,
            learning_style=learning_style,
            complexity_score=complexity_score,
            graph_nodes=graph_nodes
        )
        print(f"DEBUG: ai_tutor returned content length: {len(str(content_text)) if content_text else 0}, Error: {error}")

        if error:
            return jsonify({'error': error}), 500
        if not content_text:
            return jsonify({'error': "No content generated"}), 500

    except Exception as e:
        print(f"DEBUG: ai_tutor crashed: {e}")
        return jsonify({'error': str(e)}), 500

    return jsonify({
        'content': content_text,
        'complexity_score': complexity_score,  # expose for frontend/debugging
        'success_rate': round(success_rate, 2)
    })

@app.route('/api/tutor/quiz', methods=['POST'])
def get_tutor_quiz():
    data = request.json
    content = data.get('content')
    if not content:
        return jsonify({'message': 'Content is required'}), 400
    
    quiz = ai_tutor.generate_quiz(content)
    return jsonify({'quiz': quiz})

@app.route('/api/tutor/evaluate', methods=['POST'])
def evaluate_tutor_quiz():
    data = request.json
    content = data.get('content')
    user_answers = data.get('user_answers')
    quiz_questions = data.get('quiz_questions')
    
    if not all([content, user_answers, quiz_questions]):
        return jsonify({'message': 'Missing data for evaluation'}), 400
    
    feedback = ai_tutor.evaluate_quiz(content, user_answers, quiz_questions)
    return jsonify({'feedback': feedback})

from modules.emotional_agent import EmotionalAgent
emotional_agent = EmotionalAgent(api_key=os.getenv("GEMINI_API_KEY"))

@app.route('/api/feedback', methods=['POST'])
def save_feedback():
    current_user = get_current_learner()
    data = request.json
    
    emotion = data.get('emotion')
    topic = data.get('topic')
    note = data.get('note', '')
    
    if not emotion or not topic:
        return jsonify({'message': 'Emotion and topic are required'}), 400
        
    feedback = EmotionalFeedback(
        user_id=current_user['id'],
        topic=topic,
        emotion=emotion,
        note=note
    )
    
    try:
        db.session.add(feedback)
        db.session.commit()
        
        # Get Emotional Agent Response
        agent_response = emotional_agent.get_response(emotion, topic)
        
        return jsonify({
            'message': 'Feedback saved successfully', 
            'id': feedback.id,
            'agent_response': agent_response
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'message': 'Error saving feedback', 'error': str(e)}), 500

@app.route('/api/interactions', methods=['POST'])
def log_interaction():
    current_user = get_current_learner()
    data = request.json

    concept_id = data.get('concept_id')
    action = data.get('action')
    is_correct = data.get('is_correct')
    response_time_ms = data.get('response_time_ms', 0)  # Frontend should send this

    if not concept_id or not action:
        return jsonify({'message': 'Concept ID and action are required'}), 400

    # Log interaction
    interaction_data = {
        'concept_id': str(concept_id)[:50],  # column limit; typed topics can be longer
        'action': action,
        'is_correct': is_correct,
        'response_time_ms': response_time_ms
    }
    interaction_logger.log_interaction(current_user['id'], interaction_data)

    # Check for completion (e.g., passing a quiz)
    if action == 'quiz_completed' and is_correct:
        print(f"DEBUG: Marking concept {concept_id} as completed for user {current_user['id']}")
        completed = set(current_user.get('completed_concepts', []))
        if concept_id not in completed:
            completed.add(concept_id)
            lp_manager.update_learner(current_user['id'], {'completed_concepts': list(completed)})

    # ── Auto-Trigger Emotional Intervention (Eq. 2 + Fig. 2) ───────────────
    # Re-fetch updated interaction log to include the new interaction
    updated_user = lp_manager.get_learner(current_user['id'])
    updated_log = updated_user.get('interaction_log', []) if updated_user else []

    risk_score = affective_analyzer.get_risk_score(updated_log)
    affective_state = affective_analyzer.analyze_state(updated_log)

    # ── Q-learning loop (Eq. 3): reward the previous intervention with the
    #    newly observed affective state, then pick the next one ─────────────
    rl_feedback = None
    try:
        rl_feedback = intervention_engine.observe_outcome(current_user['id'], affective_state, is_correct)
    except Exception as e:
        print(f"DEBUG: RL update failed (non-fatal): {e}")

    auto_intervention = None
    RISK_THRESHOLD = 60  # Trigger intervention above 60% risk

    # Pages that do not show interventions opt out, which saves a Gemini call
    # and keeps the Q-learning policy from being rewarded for unseen ones.
    if (risk_score > RISK_THRESHOLD and affective_state in ('frustrated', 'confused', 'bored')
            and not data.get('skip_intervention')):
        print(f"DEBUG: Auto-intervention triggered! Risk={risk_score}, State={affective_state}")
        try:
            action = intervention_engine.choose_action(current_user['id'], affective_state)
            auto_intervention = emotional_agent.get_intervention_content(action, concept_id)
        except Exception as e:
            print(f"DEBUG: Auto-intervention failed (non-fatal): {e}")

    return jsonify({
        'message': 'Interaction logged successfully',
        'risk_score': risk_score,
        'affective_state': affective_state,
        'intervention': auto_intervention,  # None if no intervention needed
        'rl_feedback': rl_feedback
    })

# --- Learner Routes ---
@app.route('/api/learners', methods=['POST'])
def create_learner():
    """Create a new learner profile after Firebase registration."""
    data = request.get_json()
    uid = data.get('id')  # Firebase UID
    name = data.get('name', 'Learner')
    email = data.get('email', '')
    dob = data.get('dob', '')
    learning_goal = data.get('learning_goal', '')
    preferred_style = data.get('preferred_style', 'visual')

    claims = signed_in_user()
    if claims:  # never trust an ID or email sent by the client
        uid = claims['sub']
        email = claims.get('email') or email

    if not uid:
        return jsonify({'message': 'User ID is required'}), 400

    # Return existing profile if already created (idempotent)
    existing = lp_manager.get_learner(uid)
    if existing:
        return jsonify(existing), 200

    try:
        learner = lp_manager.create_learner({
            'id': uid,
            'name': name,
            'email': email,
            'dob': dob,
            'learning_goal': learning_goal,
            'preferred_style': preferred_style,
        })
        return jsonify(learner), 201
    except Exception as e:
        return jsonify({'message': 'Failed to create learner', 'error': str(e)}), 500

@app.route('/api/learners/<learner_id>', methods=['GET'])
def get_learner(learner_id):
    # Fetch learner by their ID (Firebase UID or legacy guest_user)
    if signed_in_user() or learner_id == 'me':
        current_user = get_current_learner()
    else:
        current_user = lp_manager.get_learner(learner_id)
    if not current_user and learner_id == 'guest_user':
        current_user = get_default_user()
    if not current_user:
        return jsonify({'message': 'Learner not found'}), 404

    # Dynamic Analysis
    risk_score = affective_analyzer.get_risk_score(current_user.get('interaction_log', []))
    recommendation = intervention_engine.get_recommendation(risk_score, current_user.get('current_domain', 'Programming Basics'))
    
    response = current_user.copy()
    response['risk_score'] = risk_score
    response['recommendation'] = recommendation
    
    return jsonify(response)

@app.route('/api/learners/<learner_id>/switch-domain', methods=['POST'])
def switch_domain(learner_id):
    data = request.get_json()
    new_domain = data.get('domain')
    lp_manager.update_learner(learner_id, {'current_domain': new_domain})
    return jsonify({'message': f'Switched to {new_domain}'})

@app.route('/api/domains', methods=['GET'])
def get_domains():
    return jsonify([
        {"id": "Programming Basics", "name": "Programming Basics"},
        {"id": "Mathematics Basics", "name": "Mathematics Basics"},
        {"id": "Data Science", "name": "Data Science Fundamentals"}
    ])

# --- Study Plan Routes ---
@app.route('/api/study-plans/generate', methods=['POST'])
def generate_plan():
    # Plan for the signed-in learner when the client sends its ID; fall back to the guest profile.
    body = request.get_json(silent=True) or {}
    learner_id = None if signed_in_user() else body.get('learner_id')
    current_user = (lp_manager.get_learner(learner_id) if learner_id else None) or get_current_learner()
    try:
        # Always generate fresh based on current state
        # Pass dependencies: learner_profile, kg_loader (KnowledgeGraph instance), lp_manager
        print(f"DEBUG: Requesting plan for user {current_user['id']} domain {current_user['current_domain']}")
        kg_loader = KnowledgeGraph(current_user['current_domain'])
        generator = StudyPlanGenerator(current_user, kg_loader, lp_manager)
        strategy = body.get('strategy', 'grl')
        plan = generator.generate_plan(current_user['id'], current_user['current_domain'], strategy=strategy)
        return jsonify(plan)
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'message': 'Internal Server Error', 'error': str(e)}), 500

@app.route('/api/domains/<domain>/graph/visualization', methods=['GET'])
def get_graph_viz(domain):
    try:
        kg = KnowledgeGraph(domain)
        return jsonify(kg.to_json())
    except ValueError as e:
        return jsonify({'message': str(e)}), 404
from modules.question_bank import QuestionBank
question_bank = QuestionBank()

@app.route('/api/questions/<concept_id>', methods=['GET'])
def get_question(concept_id):
    question = question_bank.get_question(concept_id)
    return jsonify(question)

@app.route('/api/learners/<learner_id>/settings', methods=['PUT'])
def update_settings(learner_id):
    data = request.get_json()
    # Update allowed fields
    allowed_fields = ['name', 'email', 'learning_goal', 'skill_level', 'theme', 'notifications', 'preferred_style']
    updates = {k: v for k, v in data.items() if k in allowed_fields}
    
    lp_manager.update_learner(learner_id, updates)
    return jsonify({'message': 'Settings updated successfully', 'user': lp_manager.get_learner(learner_id)})

@app.route('/api/learners/<learner_id>/progress', methods=['GET'])
def get_progress(learner_id):
    stats = progress_manager.get_progress_stats(learner_id)
    return jsonify(stats)

@app.route('/api/learners/<learner_id>/badges', methods=['GET'])
def get_badges(learner_id):
    badges = progress_manager.get_badges(learner_id)
    return jsonify(badges)

@app.route('/api/assistant/chat', methods=['POST'])
def chat_assistant():
    data = request.json
    message = data.get('message')
    context = data.get('context')
    
    if not message:
        return jsonify({'error': 'Message required'}), 400
        
    response = assistant.chat(message, context)
    return jsonify(response)

@app.route('/api/roadmap', methods=['POST'])
def generate_roadmap():
    data = request.json
    goal = data.get('goal')
    
    if not goal:
        return jsonify({'message': 'Goal is required'}), 400
        
    print(f"DEBUG: Generating roadmap for goal: {goal}")
    try:
        from modules.roadmap_agent import roadmap_agent
        steps, error = roadmap_agent.generate_roadmap(goal)
        
        if error:
             return jsonify({'error': error}), 500
             
        return jsonify({'steps': steps})
        
    except Exception as e:
        print(f"DEBUG: Roadmap error: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/study/generate', methods=['POST'])
def generate_study_quiz():
    data = request.json
    text = data.get('text')
    
    if not text:
        return jsonify({'message': 'Text content is required'}), 400
        
    print(f"DEBUG: Generating quiz from text length: {len(text)}")
    try:
        from modules.study_buddy_agent import study_buddy_agent
        quiz, error = study_buddy_agent.generate_quiz_from_text(text)
        
        if error:
             return jsonify({'error': error}), 500
             
        return jsonify({'quiz': quiz})
        
    except Exception as e:
        print(f"DEBUG: Study Buddy error: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/study/upload-pdf', methods=['POST'])
def upload_pdf():
    if 'file' not in request.files:
        return jsonify({'error': 'No file part'}), 400
        
    file = request.files['file']
    
    if file.filename == '':
        return jsonify({'error': 'No selected file'}), 400
        
    if file and file.filename.lower().endswith('.pdf'):
        try:
            import PyPDF2
            import io
            
            # Read file into bytes stream for PyPDF2
            file_bytes = file.read()
            pdf_file = io.BytesIO(file_bytes)
            
            pdf_reader = PyPDF2.PdfReader(pdf_file)
            text = ""
            for page in pdf_reader.pages:
                text += page.extract_text() + "\n"
            
            return jsonify({'text': text})
        except Exception as e:
            print(f"Error processing PDF: {e}")
            return jsonify({'error': f'Failed to process PDF: {str(e)}'}), 500
            
    return jsonify({'error': 'Invalid file type'}), 400

# --- Built frontend (production: one service serves the UI and the API) ---
FRONTEND_DIST = os.path.abspath(os.getenv(
    'FRONTEND_DIST', os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'frontend', 'dist')))

@app.route('/', defaults={'path': ''}, methods=['GET'])
@app.route('/<path:path>', methods=['GET'])
def serve_frontend(path):
    if path == 'api' or path.startswith('api/'):
        return jsonify({'message': 'Not found'}), 404
    if path and os.path.isfile(os.path.join(FRONTEND_DIST, path)):
        return send_from_directory(FRONTEND_DIST, path)
    # Client-side routes such as /login all load the same page
    return send_from_directory(FRONTEND_DIST, 'index.html')

if __name__ == '__main__':
    # Fix for zombie processes (Optional logic from previous context, keeping simple here)
    app.run(debug=True, port=5000)
