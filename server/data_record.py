import time
import os
from typing import Optional, List

class RecordEntry:
    event:str
    timestamp:int
    note:str

    def __str__(self):
        return ','.join([str(self.timestamp), self.event, self.note])
    
    def __init__(self, event:str, note:str, timestamp:Optional[int] = None) -> None:
        self.event = event
        self.note = note
        self.timestamp = timestamp if(timestamp is not None) else int(time.time()) # type: ignore

class CSVDataSource:
    def __init__(self, file_path: str):
        if not os.path.exists(file_path):
            open(file_path, 'w', encoding='utf-8').close()
        self.file_path = file_path

    def insert(self, entry: RecordEntry):
        with open(self.file_path, 'a', encoding='utf-8') as f:
            f.write(str(entry) + '\n')

    def read(self, n: int) -> List[RecordEntry]:
        records = []
        with open(self.file_path, 'r', encoding='utf-8') as f:
            lines = f.readlines()[-n:]
            for line in lines:
                parts = line.strip().split(',')
                if len(parts) >= 3:
                    timestamp, event, note = parts[0], parts[1], ','.join(parts[2:])
                    records.append(RecordEntry(event, note, int(timestamp)))
        return records

    def delete_all(self):
        open(self.file_path, 'w', encoding='utf-8').close()
