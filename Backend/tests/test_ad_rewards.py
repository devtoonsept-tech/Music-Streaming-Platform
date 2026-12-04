from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from services import ad_service
from services.storage_service import StorageServiceError


USER_ID = "10000000-0000-4000-a000-000000000001"
IMPRESSION_ID = "20000000-0000-4000-a000-000000000001"


class AdRewardTests(TestCase):
    @patch.object(ad_service, "get_db")
    def test_balance_counts_only_the_listeners_completed_impressions(self, get_db):
        table = get_db.return_value.table.return_value
        user_filter = table.select.return_value
        status_filter = user_filter.eq.return_value
        status_filter.eq.return_value.execute.return_value = SimpleNamespace(count=3)

        self.assertEqual(ad_service.get_listener_coin_balance(USER_ID), 3)
        get_db.return_value.table.assert_called_once_with("ad_impressions")
        table.select.assert_called_once_with("id", count="exact", head=True)
        user_filter.eq.assert_called_once_with("user_id", USER_ID)
        status_filter.eq.assert_called_once_with("status", "completed")

    @patch.object(ad_service, "get_listener_coin_balance", return_value=4)
    @patch.object(ad_service, "execute_ad_action", return_value={"success": True})
    @patch.object(ad_service, "get_impression_status", side_effect=["reserved", "completed", "completed"])
    def test_completion_and_replay_return_the_same_reward(self, status, action, balance):
        first = ad_service.complete_ad(USER_ID, IMPRESSION_ID, 10)
        replay = ad_service.complete_ad(USER_ID, IMPRESSION_ID, 10)

        self.assertEqual(first["data"], replay["data"])
        self.assertEqual(first["data"]["coins_earned"], 1)
        self.assertEqual(first["data"]["coin_balance"], 4)
        action.assert_called_once_with(
            USER_ID, "complete", p_impression_id=IMPRESSION_ID, p_played_seconds=10
        )

    @patch.object(ad_service, "get_listener_coin_balance", return_value=4)
    @patch.object(ad_service, "execute_ad_action", side_effect=ad_service.AdServiceError("Unavailable", 503))
    @patch.object(ad_service, "get_impression_status", side_effect=["reserved", "completed"])
    def test_completion_committed_before_the_response_was_lost(self, status, action, balance):
        result = ad_service.complete_ad(USER_ID, IMPRESSION_ID, 10)

        self.assertEqual(result["data"]["coin_balance"], 4)
        self.assertEqual(result["data"]["coins_earned"], 1)

    @patch.object(ad_service, "get_listener_coin_balance")
    @patch.object(ad_service, "execute_ad_action", side_effect=ad_service.AdServiceError("Playback expired", 409))
    @patch.object(ad_service, "get_impression_status", return_value="cancelled")
    def test_cancelled_impression_does_not_earn_a_coin(self, status, action, balance):
        with self.assertRaises(ad_service.AdServiceError):
            ad_service.complete_ad(USER_ID, IMPRESSION_ID, 10)
        balance.assert_not_called()

    @patch.object(ad_service, "execute_ad_action")
    @patch.object(ad_service, "get_impression_status", side_effect=ad_service.AdServiceError("Not found", 404))
    def test_other_listeners_impression_cannot_be_completed(self, status, action):
        with self.assertRaises(ad_service.AdServiceError) as error:
            ad_service.complete_ad(USER_ID, IMPRESSION_ID, 10)
        self.assertEqual(error.exception.status_code, 404)
        action.assert_not_called()

    def test_media_url_failure_releases_reserved_ad(self):
        reservation = {"data": {"impression_id": IMPRESSION_ID, "audio_path": "ad.mp3"}}
        cancel = Mock()
        with (
            patch.object(ad_service, "execute_ad_action", return_value=reservation),
            patch.object(ad_service, "get_advertisement_url", side_effect=StorageServiceError("Unavailable", 503)),
            patch.object(ad_service, "cancel_ad", cancel),
            self.assertRaises(StorageServiceError)
        ):
            ad_service.get_next_ad(USER_ID, IMPRESSION_ID)
        cancel.assert_called_once_with(USER_ID, IMPRESSION_ID)
