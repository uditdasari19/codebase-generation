"""
Acceptance rate tracking and adaptive threshold management.

This module tracks user responses to suggestions and adjusts thresholds
based on acceptance rates to optimize the suggestion frequency.
"""

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from collections import deque
from typing import Deque, Optional, Dict, Any
from enum import Enum


class SuggestionType(Enum):
    """Types of suggestions that can be made."""
    INTERVENTION = "intervention"
    ADDITION = "addition"


class UserResponse(Enum):
    """Possible user responses to suggestions."""
    ACCEPT = "accept"
    REJECT = "reject"
    IGNORE = "ignore"


@dataclass
class Suggestion:
    """Represents a suggestion made to the user."""
    id: str
    type: SuggestionType
    content: str
    timestamp: datetime
    response: Optional[UserResponse] = None
    response_timestamp: Optional[datetime] = None


@dataclass
class AcceptanceTracker:
    """
    Tracks suggestion acceptance rates and manages adaptive thresholds.
    
    This class maintains a rolling window of suggestions and user responses,
    calculates acceptance rates, and adjusts thresholds accordingly.
    """
    
    # Suggestion tracking
    suggestions: Deque[Suggestion] = field(default_factory=lambda: deque(maxlen=50))
    
    # Thresholds
    base_idle_threshold: float = 3.0  # seconds
    base_struggling_threshold: float = 0.5  # ratio for struggling detection
    
    # Adaptive thresholds (will be adjusted based on acceptance rate)
    current_idle_threshold: float = 3.0
    current_struggling_threshold: float = 0.5
    
    # Acceptance rate tracking
    acceptance_rate: float = 0.0
    total_suggestions: int = 0
    accepted_suggestions: int = 0
    
    # Configuration
    min_suggestions_for_rate: int = 10  # Minimum suggestions before calculating rate
    rate_adjustment_factor: float = 0.15  # How much to adjust thresholds
    
    def __post_init__(self):
        """Initialize with base thresholds."""
        self.current_idle_threshold = self.base_idle_threshold
        self.current_struggling_threshold = self.base_struggling_threshold
    
    def record_suggestion(self, suggestion_type: SuggestionType, content: str) -> str:
        """
        Record a new suggestion made to the user.
        
        Args:
            suggestion_type: Type of suggestion (intervention or addition)
            content: Content of the suggestion
            
        Returns:
            Suggestion ID for tracking the response
        """
        import uuid
        
        suggestion_id = str(uuid.uuid4())
        suggestion = Suggestion(
            id=suggestion_id,
            type=suggestion_type,
            content=content,
            timestamp=datetime.utcnow()
        )
        
        self.suggestions.append(suggestion)
        self.total_suggestions += 1
        
        return suggestion_id
    
    def record_response(self, suggestion_id: str, response: UserResponse) -> None:
        """
        Record the user's response to a suggestion.
        
        Args:
            suggestion_id: ID of the suggestion being responded to
            response: User's response (accept/reject/ignore)
        """
        # Find the suggestion
        for suggestion in self.suggestions:
            if suggestion.id == suggestion_id:
                suggestion.response = response
                suggestion.response_timestamp = datetime.utcnow()
                
                # Update acceptance rate
                if response == UserResponse.ACCEPT:
                    self.accepted_suggestions += 1
                
                # Recalculate acceptance rate
                self._update_acceptance_rate()
                
                # Adjust thresholds if we have enough data
                if self.total_suggestions >= self.min_suggestions_for_rate:
                    self._adjust_thresholds()
                
                break
    
    def get_acceptance_rate(self) -> float:
        """
        Get the current acceptance rate.
        
        Returns:
            Acceptance rate as a float between 0.0 and 1.0
        """
        return self.acceptance_rate
    
    def get_current_thresholds(self) -> Dict[str, float]:
        """
        Get the current adaptive thresholds.
        
        Returns:
            Dictionary with current threshold values
        """
        return {
            'idle_threshold': self.current_idle_threshold,
            'struggling_threshold': self.current_struggling_threshold,
            'acceptance_rate': self.acceptance_rate,
            'total_suggestions': self.total_suggestions,
            'accepted_suggestions': self.accepted_suggestions
        }
    
    def should_make_suggestion(self, is_idle: bool, is_struggling: bool) -> bool:
        """
        Determine if a suggestion should be made based on current state and thresholds.
        
        Args:
            is_idle: Whether the user is currently idle
            is_struggling: Whether the user appears to be struggling
            
        Returns:
            True if a suggestion should be made, False otherwise
        """
        # Only make suggestions if user is idle
        if not is_idle:
            return False
        
        # If user is struggling, always suggest (lower threshold)
        if is_struggling:
            return True
        
        # For non-struggling idle users, use adaptive threshold
        # Higher acceptance rate = more aggressive suggestions
        if self.acceptance_rate > 0.45:
            return True
        elif self.acceptance_rate < 0.25:
            return False
        else:
            # Middle ground - be conservative
            return False
    
    def get_recent_suggestions(self, hours: int = 1) -> list:
        """
        Get suggestions from the last N hours.
        
        Args:
            hours: Number of hours to look back
            
        Returns:
            List of recent suggestions
        """
        cutoff_time = datetime.utcnow() - timedelta(hours=hours)
        return [
            s for s in self.suggestions
            if s.timestamp > cutoff_time
        ]
    
    def get_suggestion_stats(self) -> Dict[str, Any]:
        """
        Get comprehensive statistics about suggestions.
        
        Returns:
            Dictionary with suggestion statistics
        """
        recent_suggestions = self.get_recent_suggestions(hours=1)
        
        # Count by type
        intervention_count = sum(1 for s in recent_suggestions if s.type == SuggestionType.INTERVENTION)
        addition_count = sum(1 for s in recent_suggestions if s.type == SuggestionType.ADDITION)
        
        # Count by response
        accepted_count = sum(1 for s in recent_suggestions if s.response == UserResponse.ACCEPT)
        rejected_count = sum(1 for s in recent_suggestions if s.response == UserResponse.REJECT)
        ignored_count = sum(1 for s in recent_suggestions if s.response == UserResponse.IGNORE)
        
        return {
            'total_recent': len(recent_suggestions),
            'intervention_count': intervention_count,
            'addition_count': addition_count,
            'accepted_count': accepted_count,
            'rejected_count': rejected_count,
            'ignored_count': ignored_count,
            'acceptance_rate': self.acceptance_rate,
            'current_thresholds': self.get_current_thresholds()
        }
    
    def reset(self) -> None:
        """
        Reset the tracker (useful for testing or starting fresh).
        """
        self.suggestions.clear()
        self.acceptance_rate = 0.0
        self.total_suggestions = 0
        self.accepted_suggestions = 0
        self.current_idle_threshold = self.base_idle_threshold
        self.current_struggling_threshold = self.base_struggling_threshold
    
    # ---------- Private methods ---------- #
    
    def _update_acceptance_rate(self) -> None:
        """Update the acceptance rate based on current data."""
        if self.total_suggestions > 0:
            self.acceptance_rate = self.accepted_suggestions / self.total_suggestions
        else:
            self.acceptance_rate = 0.0
    
    def _adjust_thresholds(self) -> None:
        """
        Adjust thresholds based on acceptance rate.
        
        Logic:
        - If acceptance rate < 0.25: Make suggestions less frequent (raise thresholds)
        - If acceptance rate > 0.45: Make suggestions more frequent (lower thresholds)
        """
        if self.acceptance_rate < 0.25:
            # User is rejecting many suggestions - be less aggressive
            self.current_idle_threshold *= (1 + self.rate_adjustment_factor)
            self.current_struggling_threshold *= (1 + self.rate_adjustment_factor)
        elif self.acceptance_rate > 0.45:
            # User is accepting many suggestions - be more aggressive
            self.current_idle_threshold *= (1 - self.rate_adjustment_factor)
            self.current_struggling_threshold *= (1 - self.rate_adjustment_factor)
        
        # Ensure thresholds don't go below reasonable minimums
        self.current_idle_threshold = max(1.0, self.current_idle_threshold)
        self.current_struggling_threshold = max(0.1, self.current_struggling_threshold) 