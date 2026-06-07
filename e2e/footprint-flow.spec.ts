import { test, expect } from '@playwright/test';
import { createTestDeviceId, registerTestDevice } from './fixtures';

const API_BASE = 'http://localhost:8000/api/v1';

test.describe('Footprint: analysis → feedback → timeline', () => {
  let deviceId: string;

  test.beforeEach(async ({ request }) => {
    deviceId = createTestDeviceId();
    await registerTestDevice(request, deviceId);
  });

  test('analyzed record appears in footprint timeline after feedback', async ({
    request,
  }) => {
    // Step 1: Analyze emotion — creates EmotionSession + Recommendation
    const analyzeRes = await request.post(`${API_BASE}/sessions/analyze`, {
      headers: { 'X-Device-ID': deviceId, 'Content-Type': 'application/json' },
      data: { text: '今天心情有点低落，想找个人少的地方坐坐' },
    });
    expect(analyzeRes.ok()).toBeTruthy();
    const analyzeBody = await analyzeRes.json();

    const sessionId = analyzeBody.session_id;
    expect(sessionId).toBeTruthy();
    expect(analyzeBody.recommendations.length).toBeGreaterThan(0);

    const firstItem = analyzeBody.recommendations[0];
    const itemId = firstItem.recommendation_item_id;
    expect(itemId).toBeTruthy();

    // Step 2: Query timeline BEFORE feedback — should be empty
    const timelineBefore = await request.get(
      `${API_BASE}/user/memory/timeline?page=1&limit=10`,
      { headers: { 'X-Device-ID': deviceId } }
    );
    expect(timelineBefore.ok()).toBeTruthy();
    const beforeBody = await timelineBefore.json();
    const entriesBefore = beforeBody.entries || [];

    // Step 3: Submit feedback — marks Recommendation as went_outcome=True + COMPLETED
    const feedbackRes = await request.post(
      `${API_BASE}/sessions/${sessionId}/feedback`,
      {
        headers: { 'X-Device-ID': deviceId, 'Content-Type': 'application/json' },
        data: {
          recommendation_item_id: itemId,
          went_out: true,
          satisfaction: 4,
          mood_after: 'better',
        },
      }
    );
    expect(feedbackRes.ok()).toBeTruthy();
    const feedbackBody = await feedbackRes.json();
    expect(feedbackBody.acknowledged).toBe(true);

    // Step 4: Query timeline AFTER feedback — should contain the record
    const timelineAfter = await request.get(
      `${API_BASE}/user/memory/timeline?page=1&limit=10`,
      { headers: { 'X-Device-ID': deviceId } }
    );
    expect(timelineAfter.ok()).toBeTruthy();
    const afterBody = await timelineAfter.json();
    const entriesAfter = afterBody.entries || [];

    // The new entry should appear in the timeline
    expect(entriesAfter.length).toBeGreaterThan(entriesBefore.length);

    // Find our entry — it should have satisfaction=4 and mood_after='better'
    const ourEntry = entriesAfter.find(
      (e: any) => e.satisfaction === 4 && e.mood_after === 'better'
    );
    expect(ourEntry).toBeTruthy();
    expect(ourEntry.date).toBeTruthy();

    // emotion_before should be populated from EmotionAnalysis
    expect(ourEntry.emotion_before).toBeTruthy();
  });

  test('timeline returns empty for user with no completed outings', async ({
    request,
  }) => {
    const timelineRes = await request.get(
      `${API_BASE}/user/memory/timeline?page=1&limit=10`,
      { headers: { 'X-Device-ID': deviceId } }
    );
    expect(timelineRes.ok()).toBeTruthy();
    const body = await timelineRes.json();
    expect(body.entries).toEqual([]);
    expect(body.has_more).toBe(false);
  });

  test('feedback with went_out=false does NOT appear in timeline', async ({
    request,
  }) => {
    // Analyze
    const analyzeRes = await request.post(`${API_BASE}/sessions/analyze`, {
      headers: { 'X-Device-ID': deviceId, 'Content-Type': 'application/json' },
      data: { text: '有点累，不太想出门' },
    });
    expect(analyzeRes.ok()).toBeTruthy();
    const { session_id: sid, recommendations } = await analyzeRes.json();
    const itemId = recommendations[0].recommendation_item_id;

    // Submit feedback with went_out=false
    const feedbackRes = await request.post(
      `${API_BASE}/sessions/${sid}/feedback`,
      {
        headers: { 'X-Device-ID': deviceId, 'Content-Type': 'application/json' },
        data: {
          recommendation_item_id: itemId,
          went_out: false,
          mood_after: 'same',
        },
      }
    );
    expect(feedbackRes.ok()).toBeTruthy();

    // Timeline should still be empty (went_out=false → not a completed outing)
    const timelineRes = await request.get(
      `${API_BASE}/user/memory/timeline?page=1&limit=10`,
      { headers: { 'X-Device-ID': deviceId } }
    );
    expect(timelineRes.ok()).toBeTruthy();
    const body = await timelineRes.json();
    expect(body.entries).toEqual([]);
  });

  test('summary reflects outing count after feedback', async ({ request }) => {
    // Get summary before
    const summaryBefore = await request.get(
      `${API_BASE}/user/memory/summary`,
      { headers: { 'X-Device-ID': deviceId } }
    );
    expect(summaryBefore.ok()).toBeTruthy();
    const beforeBody = await summaryBefore.json();
    const countBefore = beforeBody.total_outings;

    // Analyze + feedback
    const analyzeRes = await request.post(`${API_BASE}/sessions/analyze`, {
      headers: { 'X-Device-ID': deviceId, 'Content-Type': 'application/json' },
      data: { text: '想出去走走，散散心' },
    });
    const { session_id: sid, recommendations } = await analyzeRes.json();

    await request.post(`${API_BASE}/sessions/${sid}/feedback`, {
      headers: { 'X-Device-ID': deviceId, 'Content-Type': 'application/json' },
      data: {
        recommendation_item_id: recommendations[0].recommendation_item_id,
        went_out: true,
        satisfaction: 5,
        mood_after: 'much_better',
      },
    });

    // Summary total_outings should increment
    const summaryAfter = await request.get(
      `${API_BASE}/user/memory/summary`,
      { headers: { 'X-Device-ID': deviceId } }
    );
    expect(summaryAfter.ok()).toBeTruthy();
    const afterBody = await summaryAfter.json();
    expect(afterBody.total_outings).toBe(countBefore + 1);
    expect(afterBody.last_outing).toBeTruthy();
  });
});
