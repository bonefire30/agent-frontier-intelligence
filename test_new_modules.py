"""Quick test for new AFI modules."""
from analysis.builder_profiler import BuilderProfiler
from analysis.evolution_tracker import EvolutionTracker
from output.weekly_memo import WeeklyMemoGenerator

# Test builder profiler
profiler = BuilderProfiler()
docs = [{'raw_content': 'Anthropic released Claude 4', 'signal_score': 0.8, 'source_type': 'github'}]
updates = profiler.get_builder_updates(docs, top_n=5)
print('Builder updates:', updates)

# Test evolution tracker
tracker = EvolutionTracker()
topics = [{'topic': 'agent', 'signal_score': 0.9, 'evidence_count': 10}]
insights = tracker.generate_topic_insights(topics)
print('Insights:', insights)

recommended = tracker.generate_recommended_reading(topics, docs, top_n=3)
print('Recommended:', recommended)

questions = tracker.generate_open_questions([], topics)
print('Questions:', questions)

# Test weekly memo with new params
memo = WeeklyMemoGenerator().generate(
    topics=topics,
    builder_updates=updates,
    insights=insights,
    recommended_reading=recommended,
    open_questions=questions
)
print('\n=== MEMO OUTPUT ===')
print(memo)