import asyncio
import aiosqlite


async def main():
    async with aiosqlite.connect("cache.db") as db:
        await db.execute(
            "CREATE TABLE IF NOT EXISTS test (id INTEGER)"
        )
        await db.commit()

    print("SQLite connection successful!")


if __name__ == "__main__":
    asyncio.run(main())