# keyword_counter_updated_20250112.py
# This file contains the data processing logic and the Graphic User Interface (GUI) codes
 
###############################################################################
# IMPORTS
# Import required Python libraries for the application
# Why: Each import serves a specific purpose:
#   - tkinter: Provides GUI components and functionality
#   - messagebox: Displays popup messages and alerts to users
#   - filedialog: Handles file selection dialogs
#   - scrolledtext: Creates scrollable text areas
#   - Counter: Counts occurrences of items
#   - pandas: Handles Excel/CSV file operations and data manipulation
#   - os: Provides operating system functionality (file paths, etc.)
#   - re: Regular expressions for text pattern matching
#   - csv: Handles CSV file reading and writing
###############################################################################

from tkinter import *
from tkinter import messagebox, filedialog, scrolledtext
from collections import Counter
import pandas as pd
import os
import re
import csv

###############################################################################
# Part 1: DataManager Class
# Core class handling all data processing operations
# This class contains related functions (methods) and data that work together
###############################################################################

class DataManager:
    """ Manages and processes input files to find keywords and associated data. """
    
    def __init__(self):
        self.docname_df = None          # Placeholder for doc name data
        self.keywords_df = None         # Placeholder for keywords data
        self.text_files_paths = []      # List to store paths of text files in a folder

    # eads the .csv or .xlsx file and converts it to pandas dataframe.
    def read_file(self, file_path: str) -> pd:
        """ Reads the .csv or .xlsx file and converts it to pandas dataframe. """

        # Get the file extension
        file_extension = os.path.splitext(file_path)[-1].lower()
        
        if file_extension == '.csv':
            # Read as CSV
            df = pd.read_csv(file_path)

        elif file_extension in ['.xls', '.xlsx']:
            # Read as Excel
            df = pd.read_excel(file_path)
        
        return df

    # Load the Excel files into dataframes.
    def load_files(self, file1, file2):
        """ Load the Excel files into dataframes. """

        self.docname_df = self.read_file(file1)
        self.keywords_df = self.read_file(file2)

    # Process and counts keywords from text file.
    def process_text_file(self, text_file_path: str, language: str) -> dict:
        """ Process and counts keywords from text file. """

        keywords = self.__group_keywords_with_translation(language)

        with open(text_file_path, 'r', encoding='utf-8') as file:
            text = file.read()

            # Tokenize text
            tokens = re.findall(r'\b\w+\b', text)

            # List of stopwords to exclude
            stopwords_to_exclude = {"is", "are", "and", "the", "for", "of", "to", "as"}

            # Filter out stopwords
            filtered_tokens = [word for word in tokens if word.lower() not in stopwords_to_exclude]

            # Total number of words in the text
            total_words = len(filtered_tokens)

        return total_words, *self.__count_keywords(keywords, text, language)

    # Processes all text files in the given folder and writes output in a file
    def process_text_folder(self, input_folder_path: str):
        """ Processes all text files in the given folder and writes output in a file """
    
        self.text_files_paths = [
            os.path.join(input_folder_path, f)
            for f in os.listdir(input_folder_path)
            if f.endswith(".txt")
        ]

        output_file = "output.csv"      # Name of output file
        primary_fields = ['ISO Alpha-3 code', 'File Name', 'Year of publication', 'Language',  'Number of words', 'Total References in Documents', 'Keyword Sentences']  # Define fixed columns for output file

        rows = []  # Store all rows temporarily to calculate dynamic fieldnames
        for text_file in self.text_files_paths:
            file_metadata = self._get_textfile_metadata(text_file)
            language = file_metadata["Language"]
            total_words, total_keywords, keywords_count, keyword_lines = self.process_text_file(text_file, language)
            
            keyword_sentences = ""
            for keyword, lines in keyword_lines.items():
               if lines:  # Check if there are any sentences for this keyword
                  keyword_sentences += " ".join(lines) + " "
            keyword_sentences = keyword_sentences.strip()


            # Sort the Counter object by values (descending order), capitalize the keys
            sorted_keywords_counts = {k.capitalize(): v for k, v in sorted(keywords_count.items())}

            # Prepare the row for the CSV
            row = {}
            row.update(file_metadata)
            row.update(
                {
                    "Number of words": total_words,
                    "Total References in Documents": total_keywords,
                    "Keyword Sentences": keyword_sentences,  # Add this line for the sentences
                }
            )
            row.update(sorted_keywords_counts)

            rows.append(row)

        # Ensure consistent order of fieldnames 
        dynamic_fields = sorted({k.capitalize() for row in rows for k in row.keys() if k not in primary_fields})
        all_fieldnames = primary_fields + dynamic_fields

        with open(output_file, mode="w", newline="", encoding="utf-8") as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=all_fieldnames)

            # Write header
            writer.writeheader()

            # Write all rows
            for row in rows:
                writer.writerow(row)


    def _get_textfile_metadata(self, text_file_path: str) -> dict:
        """ Returns the file's ISO code, name, publication year and language from the docname dataframe """
        
        # Determine the language of text file
        file_name = text_file_path.split('\\')[-1].replace('.txt', '')
        language_row = self.docname_df[self.docname_df['File Name'] == file_name]

        if language_row.empty:
            raise ValueError(f"File name {file_name} not found in language file.")

        iso_alpha_3 = language_row['ISO Alpha-3 code'].values[0]
        filename = language_row['File Name'].values[0]
        year_of_publication = language_row['Year of publication'].values[0]
        language = language_row['Language'].values[0]
        
        return  {'ISO Alpha-3 code': iso_alpha_3, 'File Name': filename, 'Year of publication': year_of_publication, 'Language': language}


    def __group_keywords_with_translation(self, text_file_language: str) -> dict:
        """ Groups keywords with their translations. """

        language = text_file_language.capitalize()

        if language not in self.keywords_df.columns:
            #raise ValueError(f"No translation found for '{language}' language.")
            language = "english"

        if language.lower() == "english":
            selected_df = self.keywords_df[["Keywords"]]
            cleaned_selected_df = selected_df.dropna(subset=['Keywords'], how='all')
        else:
            selected_df = self.keywords_df[["Keywords", language]]
            cleaned_selected_df = selected_df.dropna(subset=['Keywords', language], how='all')

        # Create a dictionary to store the grouped translations
        grouped_keywords = {}
        current_keyword = None

        # Loop through each row and group translations by keyword
        for index, row in cleaned_selected_df.iterrows():
            if pd.notna(row['Keywords']) and row['Keywords'] != '':
                current_keyword = row['Keywords']
            
            if language.lower() == "english":
                translation = row["Keywords"]
            else:
                translation = row[language]
            
            if pd.isna(translation):
                translation = ""

            # If current_keyword is already in grouped, append the translation
            if current_keyword in grouped_keywords:
                grouped_keywords[current_keyword].append(translation)
            else:
                # Otherwise, create a new entry for the current_keyword
                grouped_keywords[current_keyword] = [translation]

        return grouped_keywords


    def __count_keywords(self, keywords: dict, text: str, language: str):
        """ Counts occurances of keywords in a given text. """
        
        reversed_keywords = {}
        for key, values in keywords.items():
            for word in values:
                if language != "English":
                    word = word.replace('"', '')
                reversed_keywords[word] = key

        # Initialize counters and storage
        keyword_counts = Counter()
        keyword_lines = {keyword: [] for keyword in keywords}

        # Language-specific preprocessing
        if language in {"Mandarin", "Japanese", "Chinese"}:
            text = re.sub(r'\s+', '', text)  # Remove all whitespace
            sentences = re.split(r'(?<=[。！？])', text)  # Split by Chinese/Japanese delimiters
            patterns = {keyword: re.compile(re.escape(keyword)) for keyword in reversed_keywords}
        else:
            text = re.sub(r'\s+', ' ', text)  # Normalize whitespace
            sentences = re.split(r'(?<=[.!?])\s+', text)
            # Pre-compile regex patterns for performance
            patterns = {keyword: re.compile(rf'\b{re.escape(keyword)}\b', re.IGNORECASE) for keyword in reversed_keywords}

        # Process sentences and count keywords
        for sentence in sentences:
            for keyword, pattern in patterns.items():
                occurrences = pattern.findall(sentence)
                count = len(occurrences)
                if keyword == "":
                    count = 0
                keyword_counts[reversed_keywords[keyword]] += count
                keyword_lines[reversed_keywords[keyword]].extend([sentence.strip()] * count)

        # Calculate total keywords
        total_keywords = sum(keyword_counts.values())

        # Remove newline characters from lines
        for keyword in keyword_lines:
            keyword_lines[keyword] = [line.replace('\n', ' ') for line in keyword_lines[keyword]]

        return total_keywords, keyword_counts, keyword_lines

###############################################################################
# Part 2: Graphical User Interface (GUI)
# This section contains the code for the graphical user interface (GUI)
###############################################################################

class Main(Tk):
    'Displays the Main Window of the GUI'

    def __init__(self):
        super(Main, self).__init__()

        self.title('Keywords Counters')
        self.geometry('1080x770+550+100')
        self.resizable(0,0)
        self.focus()
        self.configure(bg = '#4A4A4C')

        self.font1 = ("Arial", 10, 'bold')
        self.font2 = ("Arial", 10)
        self.font3 = ("Arial", 11, 'bold')
        self.font4 = ("Arial", 11)
        self.font5 = ("Arial", 12, 'bold')
        self.font6 = ("Arial", 12)

        self.data_manager = DataManager()
        self.selected_folder = None
        self.selected_docname_file = None
        self.selected_keywords_file = None

        self.file_number = 0

        self.populate_window()


    def populate_window(self):
        """ Populates the Main Window with Widgets """

        # Window Title
        Label(self, text = 'Keywords Counters'.upper(),
              fg = '#EEEEEE',
              bg = '#1C1C1E',
              font = ("Arial", 16, 'bold')).pack(pady = 8, fill = X, ipady = 5)

        ## FRAME FOR USER INPUT ##
        input_frame = Frame(self, bg = '#4A4A4C')
        input_frame.pack(pady = 15)

        # Input for Input Folder
        Label(input_frame, text = "Input Folder".upper(), font = self.font3, fg = '#EEEEEE', bg = '#4A4A4C').grid(row = 0, column = 0, sticky = E)
        self.folder_entry = Entry(input_frame, width = 50, font = self.font4)
        self.folder_entry.grid(row = 0, column = 1, padx = 10)

        select_folder_button = Button(input_frame, text = "Select".upper(),
                               font = self.font3,
                               width = 8,
                               fg = '#EEEEEE',
                               bg = '#3A3A3C',
                               command = self.select_folder)
        select_folder_button.grid(row = 0, column = 2)


        # Input for Doc Name File
        Label(input_frame, text = "Doc Name File".upper(), font = self.font3, fg = '#EEEEEE', bg = '#4A4A4C').grid(row = 1, column = 0, sticky = E)
        self.doc_name_entry = Entry(input_frame, width = 50, font = self.font4)
        self.doc_name_entry.grid(row = 1, column = 1, padx = 10)

        select_doc_name_file_button = Button(input_frame, text = "Select".upper(),
                                             font = self.font3,
                                             width = 8,
                                             fg = '#EEEEEE',
                                             bg = '#3A3A3C',
                                             command = self.select_doc_name_file)
        select_doc_name_file_button.grid(row = 1, column = 2, pady = 7)


        # Input for Keywords File
        Label(input_frame, text = "Keywords File".upper(), font = self.font3, fg = '#EEEEEE', bg = '#4A4A4C').grid(row = 2, column = 0, sticky = E)
        self.keywords_entry = Entry(input_frame, width = 50, font = self.font4)
        self.keywords_entry.grid(row = 2, column = 1, padx = 10)

        select_keywords_file_button = Button(input_frame, text = "Select".upper(),
                                             font = self.font3,
                                             width = 8,
                                             fg = '#EEEEEE',
                                             bg = '#3A3A3C',
                                             command = self.select_keywords_file)
        select_keywords_file_button.grid(row = 2, column = 2)


        # Output Button
        output_button = Button(self, text = "Output".upper(),
                               font = self.font3,
                               width = 8,
                               fg = '#EEEEEE',
                               bg = '#3A3A3C',
                               command = self.output)
        output_button.pack()


        ### FRAME FOR INDIVIUAL FILE VIEW ###
        input_frame2 = Frame(self, bg = '#4A4A4C')
        input_frame2.pack(pady = 15)

        Label(input_frame2, text = "CURRENT TEXT FILE".upper(), font = self.font3, fg = '#EEEEEE', bg = '#4A4A4C').grid(row = 0, column = 0, sticky = E)
        self.textfile_entry = Entry(input_frame2, width = 40, font = self.font4)
        self.textfile_entry.grid(row = 0, column = 1, padx = 10)


        # Previous Button
        prev_button = Button(input_frame2, text = "Prev".upper(),
                               font = self.font3,
                               width = 8,
                               fg = '#EEEEEE',
                               bg = '#3A3A3C',
                               command = self.previous)
        prev_button.grid(row = 0, column = 2)

        # Next Button
        next_button = Button(input_frame2, text = "Next".upper(),
                               font = self.font3,
                               width = 8,
                               fg = '#EEEEEE',
                               bg = '#3A3A3C',
                               command = self.next)
        next_button.grid(row = 0, column = 3, padx = 10)


        # Clear Button
        self.clear_button = Button(self, text = "Clear".upper(),
                                   font = self.font3,
                                   width = 10,
                                   fg = '#EEEEEE',
                                   bg = '#3A3A3C',
                                   command = self.clear_all)
        self.clear_button.pack()


        # Output Frame
        output_frame = Frame(self, bg = '#4A4A4C')
        output_frame.pack(padx = 10, pady = (20,0))

        # Create a frame to hold the Listbox and Scrollbar
        keywords_frame = Frame(output_frame)
        keywords_frame.pack(side = LEFT, padx = 10)

        # Create a Listbox
        self.keyword_listbox = Listbox(keywords_frame, width = 45, height = 21, font = self.font6)
        self.keyword_listbox.pack(side = LEFT)
        self.keyword_listbox.bind("<ButtonRelease-1>", self.display_keyword_lines)

        # Create a Scrollbar and attach it to the Listbox
        scrollbar = Scrollbar(keywords_frame, orient = VERTICAL, command = self.keyword_listbox.yview)
        scrollbar.pack(side = RIGHT, fill = Y)
        self.keyword_listbox.config(yscrollcommand = scrollbar.set)

        sentence_frame = Frame(output_frame)
        sentence_frame.pack(padx = 10)

        # Scrolled Textbox for Output
        self.output_box = scrolledtext.ScrolledText(sentence_frame, wrap = WORD, width = 65, height = 25)
        self.output_box.pack()


    def select_folder(self):
        """ Opens folder dialog to select a folder. """

        # Get the current working directory
        initial_dir = os.getcwd()  

        # Open a dialog to choose a directory
        folder_path = filedialog.askdirectory(
            initialdir = initial_dir,
            title = "Select a Folder"
        )

        # Check if a folder was selected
        if folder_path:
            self.folder_entry.delete(0, END)
            self.folder_entry.insert(0, folder_path)


    def select_doc_name_file(self):
        """ Opens a file dialog to select a .xlsx or .csv file. """

        # Get the current working directory
        initial_dir = os.getcwd()

        # Open a dialog to choose a file
        file_path = filedialog.askopenfilename(
            initialdir = initial_dir,
            title = "Select an Excel or CSV File",
            filetypes = [("Excel Files", "*.xlsx"), ("CSV Files", "*.csv")]  # Allow only .xlsx and .csv
        )

        # Check if a file was selected
        if file_path:
            self.doc_name_entry.delete(0, END)
            self.doc_name_entry.insert(0, file_path)


    def select_keywords_file(self):
        """ Opens a file dialog to select a .xlsx or .csv file. """

        # Get the current working directory
        initial_dir = os.getcwd()

        # Open a dialog to choose a file
        file_path = filedialog.askopenfilename(
            initialdir = initial_dir,
            title = "Select an Excel or CSV File",
            filetypes = [("Excel Files", "*.xlsx"), ("CSV Files", "*.csv")]  # Allow only .xlsx and .csv
        )

        # Check if a file was selected
        if file_path:
            self.keywords_entry.delete(0, END)
            self.keywords_entry.insert(0, file_path)


    def output(self):
        """ Process the user selected files and generates output. """

        # Get user selections
        self.selected_folder = self.folder_entry.get()
        self.selected_doc_name_file = self.doc_name_entry.get()
        self.selected_keywords_file = self.keywords_entry.get()

        # Check if the folder entry is empty
        if not self.selected_folder.strip():  # Handle empty or whitespace-only input
            messagebox.showerror("Error", "No folder selected. Please select a file before processing.")
            return  # Stop further processing
        
        # Check if the doc_name_file entry is empty
        if not self.selected_doc_name_file.strip():  # Handle empty or whitespace-only input
            messagebox.showerror("Error", "No doc name file selected. Please select a file before processing.")
            return  # Stop further processing
        
        # Check if the keywords_file entry is empty
        if not self.selected_keywords_file.strip():  # Handle empty or whitespace-only input
            messagebox.showerror("Error", "No keywords file selected. Please select a file before processing.")
            return  # Stop further processing

        # Process the folder & files
        try:
            self.data_manager.load_files(self.selected_doc_name_file, self.selected_keywords_file)
            self.data_manager.process_text_folder(self.selected_folder)
            messagebox.showinfo("Success", "Output file generated successfully!")
            
        except Exception as e:
            messagebox.showerror("Error", f"An error occurred while processing the file:\n{e}")


        # Processes and shows keyword data for previous text file inside the folder
        current_textfile = self.data_manager.text_files_paths[self.file_number]
        self.textfile_entry.delete(0, END)
        self.textfile_entry.insert(0, current_textfile)
        
        file_metadata = self.data_manager._get_textfile_metadata(current_textfile)
        output_tuple = self.data_manager.process_text_file(current_textfile, file_metadata['Language'])
        self.display_keywords(output_tuple, file_metadata)


    def previous(self):
        """ Processes and shows keyword data for previous text file inside the folder """
        
        self.clear
        if self.file_number > 0:
            self.file_number -= 1
            current_textfile = self.data_manager.text_files_paths[self.file_number]
            
            self.textfile_entry.delete(0, END)
            self.textfile_entry.insert(0, current_textfile)
            
            file_metadata = self.data_manager._get_textfile_metadata(current_textfile)
            output_tuple = self.data_manager.process_text_file(current_textfile, file_metadata['Language'])
            self.display_keywords(output_tuple, file_metadata)


    def next(self):
        """ Processes and shows keyword data for next text file inside the folder """

        self.clear
        if self.file_number < len(self.data_manager.text_files_paths) - 1:
            self.file_number += 1
            current_textfile = self.data_manager.text_files_paths[self.file_number]
            
            self.textfile_entry.delete(0, END)
            self.textfile_entry.insert(0, current_textfile)
            
            file_metadata = self.data_manager._get_textfile_metadata(current_textfile)
            output_tuple = self.data_manager.process_text_file(current_textfile, file_metadata['Language'])
            self.display_keywords(output_tuple, file_metadata)

  
    def display_keywords(self, keywords_data: tuple, file_metadata: dict):
        """" Displays the keywords in the listbox """

        self.keyword_listbox.delete(0, END)
        self.keyword_lines = keywords_data[3]

        # Insert total count of words in the listbox
        self.keyword_listbox.insert(END, f"  File Name: {file_metadata['File Name']}")
        self.keyword_listbox.insert(END, f"  Year of Publication: {file_metadata['Year of publication']}")
        self.keyword_listbox.insert(END, f"  Language: {file_metadata['Language']}")
        self.keyword_listbox.insert(END, f"  Total Words: {keywords_data[0]}")
        self.keyword_listbox.insert(END, " ")
        self.keyword_listbox.insert(END, " ")

        # Insert climate related keywords in the listbox
        self.keyword_listbox.insert(END, f"  {'Keywords'.upper()}")
        self.keyword_listbox.insert(END, f"  Total: {keywords_data[1]}")
        self.keyword_listbox.insert(END, " ")
        self.keyword_listbox.insert(END, "  Click to view the full sentence mentioning the keywords")
        self.keyword_listbox.itemconfig(END, {'fg': 'red'})
        self.keyword_listbox.insert(END, " ")

        if keywords_data[1] > 0:
            for keyword, count in keywords_data[2].items():
                if count > 0:
                    self.keyword_listbox.insert(END, f"  {keyword}:    {count}")
        else:
            self.keyword_listbox.insert(END, f"  No Keywords Found!")


    def display_keyword_lines(self, event):
        """ Displays the lines in which a particular keyword occurs """

        try:
            self.output_box.configure(state = NORMAL)

            selected_index = self.keyword_listbox.curselection()

            if selected_index:
                selected_item = self.keyword_listbox.get(selected_index)
                keyword = selected_item.split(":")[0].strip()  # Extract keyword part
                self.output_box.delete("1.0", END)  # Clear previous content
                
                for number, line in enumerate(self.keyword_lines[keyword], start = 1):
                    self.output_box.insert(END, f"{number}. {line}.\n\n")

            self.output_box.configure(state = DISABLED)
    
        except KeyError:
            pass


    def clear(self):
        """ Clears all the content in listbox and output box """

        self.output_box.configure(state = NORMAL)
        self.keyword_listbox.delete(0, END)
        self.output_box.delete("1.0", END)
        self.textfile_entry.delete(0, END)


    def clear_all(self):
        """ Clears all the enteries, listbox, and output box """

        self.folder_entry.delete(0, END)
        self.doc_name_entry.delete(0, END)
        self.keywords_entry.delete(0, END)
        self.clear()



if __name__ == "__main__":
    main = Main()
    main.mainloop()