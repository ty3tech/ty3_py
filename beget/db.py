import mysql.connector
from mysql.connector import errorcode
import time
from typing import Callable

class TableSchema:
    def __init__(self, name, *columns, **kwargs):
        self.name = name
        self.columns = columns
        self.engine = kwargs["engine"]  if "engine" in kwargs else "INNODB"

    def schema_name(*values):
        return select(values, lambda value: "`{0}`".format(value))

class IndexSchema:
    def __init__(self, index_type = None, columns:list[str]=None):
        self.index_type = index_type
        self.columns = columns

    def get_table_statement(self):
        return "{0}{1}INDEX ()".format(self.index_type, "" if self.index_type is None else " ")

    def get_create_statement(self):
        return "{0}{1}INDEX".format(self.index_type, "" if self.index_type is None else " ")

class ColumnSchema:
    def __init__(self, name:str, data_type:str, is_pk:bool=False, is_key:bool=False, is_nullable:bool=True, 
                 auto_increment:bool=False, default_value=None, index:IndexSchema = None):
        self.name = name
        self.data_type = data_type
        self.is_pk = is_pk
        self.is_key = is_key
        self.auto_increment = auto_increment
        self.is_nullable = is_nullable
        self.default_value = default_value
        self.index = index

class ForeignKeySchema:
    def __init__(self) -> None:
        pass

class DataRow(dict):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

    def get_columns(self):
        names = []
        for i, key in enumerate(self):
            names.append("`{0}`".format(key))
        
        return ",".join(names)
    
    def get_values(self):
        values = []
        for i, key in enumerate(self):
            value = self[key]

            # TODO: datetime formatting
            # if type(value) is time.struct_time:
            #     pass
            if type(value) is str:
                value = "'{0}'".format(value)
            else:
                value = "{0}".format(value)

            values.append(value)
        
        return ",".join(values)

class MySqlServer:
    def __init__(self, config) -> None:
        self.conn = mysql.connector.connect(**config)
        self.cursor = self.conn.cursor()

    def use(self, db_name, auto_create=False):
        try:
            self.cursor.execute("USE {}".format(db_name))
            self.conn.database = db_name
        except mysql.connector.Error as ex:
            if ex.errno == errorcode.ER_BAD_DB_ERROR:
                if (auto_create):
                    self.create_database(db_name)
                    self.conn.database = db_name
                else:
                    print("Database {} does not exists and auto_create is false.".format(db_name))
            else:
                print(ex)

    def create_database(self, db_name):
        try:
            self.cursor.execute(
                "CREATE DATABASE {} DEFAULT CHARACTER SET 'utf8'".format(db_name))
            print("Database {} created successfully.".format(db_name))
        except mysql.connector.Error as ex:
            print("Failed creating database: {}".format(ex))

    def create_table(self, tableSchema:TableSchema):
        try:
            sql = "CREATE TABLE IF NOT EXISTS `{0}` (".format(tableSchema.name)
            columns = []
            constraints = []

            for column in tableSchema.columns:
                attrs = []
                
                if not column.is_nullable:
                    attrs.append("NOT NULL")

                if column.default_value is not None:
                    attrs.append(" DEFAULT {0}".format(column.default_value))

                if (column.auto_increment):
                    attrs.append("AUTO_INCREMENT")

                if (column.is_pk):
                    constraints.append("PRIMARY KEY (`{0}`)".format(column.name))

                if (column.index is not None):
                    constraints.append(column.index.get_create_statement())

                # if (column.is_key):
                #     constraints.append("KEY `{0}` (`{0}`)".format(column.name))

                # TODO: FK constraints

                columns.append("`{0}` {1}{2}{3}".format(column.name, column.data_type, " " if len(attrs) > 0 else "", " ".join(attrs)))

            columns.extend(constraints)
            sql += ",".join(columns)
            sql += ") ENGINE={0}".format(tableSchema.engine)

            print(self.cursor.execute(sql))
            self.conn.commit()
        except mysql.connector.Error as ex:
            if ex.errno == errorcode.ER_TABLE_EXISTS_ERROR:
                print("Table {0} already exists".format(tableSchema.name))
            else:
                raise ex

    def insert(self, table_name:str, *rows:list[DataRow]):
        results = []
        for row in rows:
            sql = "INSERT INTO `{0}` ({1}) VALUES ({2});".format(table_name, row.get_columns(), row.get_values())

            self.cursor.execute(sql)
            results.append(self.cursor.lastrowid)
        
        self.conn.commit()
        return results
        
    def exec_non_query(self, sql):
        pass

    def exec_query(self, sql):
        pass

def select(values:list, predicate:Callable[[any], any]):
    result = []
    for value in values:
        result.append(predicate(value))

    return result