import enum
import json
from sqlalchemy import Column, String, Integer, Float, Date, ForeignKey, Boolean, Text
from sqlalchemy.orm import relationship
from datetime import datetime, timezone
from database import Base, DateTimeUTC, ID_JAMAIS_REUTILISE


class Tendance(enum.Enum):
    progression = "progression"
    stable = "stable"
    declin = "declin"


class RecommendationType(enum.Enum):
    concours = "concours"
    repos = "repos"
    entrainement_leger = "entrainement_leger"
    reforme = "reforme"


class AIRecommendation(Base):
    __tablename__ = "ai_recommendations"
    __table_args__ = ID_JAMAIS_REUTILISE
    id = Column(Integer, primary_key=True, autoincrement=True)
    pigeon_id = Column(String, ForeignKey("pigeons.id"), nullable=False, index=True)
    generated_at = Column(DateTimeUTC(), default=lambda: datetime.now(timezone.utc))
    score_forme = Column(Float, nullable=True)        # 0-100
    score_endurance = Column(Float, nullable=True)    # 0-100
    score_vitesse = Column(Float, nullable=True)      # 0-100
    score_global = Column(Float, nullable=True)       # 0-100
    tendance = Column(String(20), nullable=True)      # progression/stable/declin
    recommendation = Column(String(30), nullable=True)  # concours/repos/entrainement_leger/reforme
    confiance = Column(Float, nullable=True)          # 0-1
    facteurs_explicatifs = Column(Text, nullable=True)  # JSON sérialisé
    title = Column(String(120), nullable=True)
    message = Column(Text, nullable=True)
    action = Column(Text, nullable=True)
    resolved = Column(Boolean, default=False, nullable=False)
    resolved_at = Column(DateTimeUTC(), nullable=True)
    outcome = Column(String(30), nullable=True)
    # rentre_classe / rentre_non_classe / non_rentre_jour / perdu / non_engage
    outcome_notes = Column(Text, nullable=True)
    outcome_date = Column(Date, nullable=True)
    created_at = Column(DateTimeUTC(), default=lambda: datetime.now(timezone.utc))
    pigeon = relationship("Pigeon")


class AISnapshot(Base):
    __tablename__ = "ai_snapshots"
    __table_args__ = ID_JAMAIS_REUTILISE
    id = Column(Integer, primary_key=True, autoincrement=True)
    pigeon_id = Column(String, ForeignKey("pigeons.id"), nullable=False, index=True)
    snapshot_date = Column(Date, nullable=False, index=True)
    snapshot_version = Column(String(20), default="v1", nullable=False)
    feature_set_version = Column(String(20), default="core_v1", nullable=False)
    features = Column(Text, nullable=True)  # JSON sérialisé — 20 features
    created_at = Column(DateTimeUTC(), default=lambda: datetime.now(timezone.utc))
    pigeon = relationship("Pigeon")


class ConcoursFeedback(Base):
    """
    Feedback réel après concours — cœur du futur modèle collectif.
    Lie un snapshot AISnapshot à un résultat concours observé.
    Conçu pour l'agrégation anonymisée inter-éleveurs (opt-in).
    """
    __tablename__ = "concours_feedback"
    __table_args__ = ID_JAMAIS_REUTILISE
    id = Column(Integer, primary_key=True, autoincrement=True)
    pigeon_id = Column(String, ForeignKey("pigeons.id"), nullable=False, index=True)
    snapshot_id = Column(Integer, ForeignKey("ai_snapshots.id"), nullable=True)
    recommendation_id = Column(Integer, ForeignKey("ai_recommendations.id"), nullable=True)
    concours_date = Column(Date, nullable=False, index=True)
    distance_km = Column(Float, nullable=True)
    conditions_meteo = Column(String(50), nullable=True)
    outcome = Column(String(30), nullable=False)
    classement = Column(Integer, nullable=True)
    vitesse_mpm = Column(Float, nullable=True)
    nb_engages = Column(Integer, nullable=True)
    notes = Column(Text, nullable=True)
    share_anonymized = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTimeUTC(), default=lambda: datetime.now(timezone.utc))
    pigeon = relationship("Pigeon")
    snapshot = relationship("AISnapshot")
    recommendation = relationship("AIRecommendation")


class SportEvent(Base):
    __tablename__ = "sport_events"
    __table_args__ = ID_JAMAIS_REUTILISE
    id = Column(Integer, primary_key=True, autoincrement=True)
    pigeon_id = Column(String, ForeignKey("pigeons.id"), nullable=False, index=True)
    event_type = Column(String(50), nullable=False)  # training/nutrition/recovery/race/health/recommendation_generated
    event_date = Column(Date, nullable=False, index=True)
    payload = Column(Text, nullable=True)  # JSON sérialisé
    created_at = Column(DateTimeUTC(), default=lambda: datetime.now(timezone.utc))
    pigeon = relationship("Pigeon")
