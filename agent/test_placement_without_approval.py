"""Verify that direct order placement without approval is rejected."""

import asyncio
from uuid import uuid4

import httpx2

from mcp_server.config import BACKEND_API_URL


async def main():
    async with httpx2.AsyncClient(
        base_url=BACKEND_API_URL,
        timeout=30.0,
    ) as client:

        print("Creating evaluation user...")

        response = await client.post(
            "/api/eval/token",
            json={
                "diet": "veg",
                "allergens": [],
                "city": "Bengaluru",
                "budget": 500,
            },
        )
        response.raise_for_status()

        token = response.json()["token"]
        headers = {"Authorization": f"Bearer {token}"}

        print("Evaluation user created.")

        # Deliberately use an approval ID that does not exist.
        fake_approval_id = str(uuid4())

        print("\nAttempting placement without an approval record...")

        response = await client.post(
            "/api/orders/place",
            headers=headers,
            json={
                "approval_id": fake_approval_id,
                "additional_confirmation": False,
            },
        )

        if response.status_code != 404:
            raise AssertionError(
                f"Expected HTTP 404, received {response.status_code}: "
                f"{response.text}"
            )

        detail = response.json().get("detail", "")
        print("Backend rejection:", response.status_code)
        print("Reason:", detail)

        if "approval" not in str(detail).lower():
            raise AssertionError("Unexpected rejection reason.")

        print("\nMissing approval: BLOCKED")
        print("Order placement: NOT PERFORMED")
        print("SUCCESS: Backend approval enforcement verified.")


if __name__ == "__main__":
    asyncio.run(main())