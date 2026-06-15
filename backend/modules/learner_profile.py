from models import User, Interaction
import json
import uuid
import math
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, date

class LearnerProfile:
    def __init__(self, db):
        self.db = db

    def calculate_age(self, dob_str):
        if not dob_str: return 25
        try:
            born = datetime.strptime(dob_str, "%Y-%m-%d").date()
            today = date.today()
            return today.year - born.year - ((today.month, today.day) < (born.month, born.day))
        except ValueError:
            return 25

    def get_success_rate(self, interaction_log, window=20):
        """
        Computes Es ∈ [0, 1] — the learner's historical success rate.
        Uses the last `window` interactions (default: 20).
        Es = (correct interactions) / total interactions
        """
        if not interaction_log:
            return 0.5  # Default to 50% when no history exists
        recent = interaction_log[-window:]
        correct = sum(1 for log in recent if log.get('is_correct', False))
        return correct / len(recent)

    def compute_complexity_score(self, age, success_rate, alpha=3.0, beta=2.0, gamma=1.0):
        """
        Computes the Developmental Complexity Score C(u) using Equation 1:

            C(u) = α × log10(Au) + β × Es + γ

        Parameters:
            age (int):          Learner age Au in years (min clamped to 5)
            success_rate (float): Es ∈ [0, 1] — historical quiz success rate
            alpha (float):      Weight for age component (default: 3.0)
            beta (float):       Weight for success rate (default: 2.0)
            gamma (float):      Baseline offset (default: 1.0)

        Returns:
            float: Complexity score (roughly 2.0 – 9.0 for typical learner profiles)
        """
        safe_age = max(age, 5)  # log10(0) is undefined; clamp to minimum age 5
        score = alpha * math.log10(safe_age) + beta * success_rate + gamma
        return round(score, 2)

    def create_learner(self, data):
        # Check if email exists — skip if an explicit ID is provided (Firebase UID-based creation)
        explicit_id = data.get('id')
        if not explicit_id:
            if User.query.filter_by(email=data['email']).first():
                raise ValueError("Email already registered")

        # Calculate Age and Skill Level from DOB
        dob = data.get('dob')
        age = self.calculate_age(dob) if dob else 25
        
        if age < 13:
            skill_level = 'beginner'
            initial_domain = 'Mathematics Basics'
        elif age < 18:
            skill_level = 'intermediate'
            initial_domain = 'Programming Basics'
        else:
            skill_level = 'advanced'
            initial_domain = 'Data Science Fundamentals'

        # Password is optional — Firebase users authenticate externally
        raw_password = data.get('password', '')
        hashed = generate_password_hash(raw_password) if raw_password else 'firebase_auth'

        new_user = User(
            id=explicit_id or str(uuid.uuid4()),
            name=data['name'],
            email=data['email'],
            password_hash=hashed,
            dob=dob,
            age=age,
            skill_level=skill_level,
            learning_goal=data.get('learning_goal', ''),
            preferred_style=data.get('preferred_style', 'visual'),
            current_domain=data.get('current_domain', initial_domain),
            completed_concepts='[]'
        )
        
        self.db.session.add(new_user)
        self.db.session.commit()
        return new_user.to_dict()


    def get_learner(self, learner_id):
        user = User.query.get(learner_id)
        if user:
            user_dict = user.to_dict()
            # Fetch interactions
            interactions = Interaction.query.filter_by(user_id=learner_id).all()
            user_dict['interaction_log'] = [i.to_dict() for i in interactions]
            return user_dict
        return None

    def get_learner_by_email(self, email):
        user = User.query.filter_by(email=email).first()
        return user.to_dict() if user else None

    def validate_login(self, email, password):
        user = User.query.filter_by(email=email).first()
        if user and check_password_hash(user.password_hash, password):
            return user.to_dict()
        return None

    def update_learner(self, learner_id, updates):
        user = User.query.get(learner_id)
        if user:
            for key, value in updates.items():
                if key == 'completed_concepts':
                    user.completed_concepts = json.dumps(value)
                elif hasattr(user, key):
                    setattr(user, key, value)
            self.db.session.commit()
            return self.get_learner(learner_id) # Return full dict with interactions
        return None
