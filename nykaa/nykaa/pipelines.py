from nykaa.database.connection import create_database, get_connection
from nykaa.database.category import INSERT_CATEGORY, CREATE_CATEGORY_TABLE
from nykaa.items import NykaaItem


class NykaaPipeline:

    def open_spider(self, spider):
        create_database()

        self.connection = get_connection(database="nykaa_scrapy")
        self.cursor = self.connection.cursor()

        self.cursor.execute(CREATE_CATEGORY_TABLE)
        self.connection.commit()

    def process_item(self, item, spider):
        if isinstance(item, NykaaItem):

            self.cursor.execute(
                INSERT_CATEGORY,
                (
                    item.parent,
                    item.parent_url,
                    item.child,
                    item.child_url,
                    "pending",
                ),
            )

            self.connection.commit()

        return item

    def close_spider(self, spider):
        self.cursor.close()
        self.connection.close()
