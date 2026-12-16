# -*- coding: utf-8 -*-
"""
------------------------------------------------------------

Name:           Treatment Planning Helper
Description:    A script for assisting with tasks in raystation
Institution:    Haukeland University Hospital, The Cancer Clinic
Authors:        Johan Martin Søbstad,
Creation tools: Spyder@Anaconda, ChatGPT@OpenAi, Copilot@Microsoft

------------------------------------------------------------

RS version:     16.0.0.847
Py version:     3.11.5
Libraries:      numpy, pydicom (see imports below)

------------------------------------------------------------

Use at your own risk. 

------------------------------------------------------------

New external user?
If you want to adapt it to your workflow, start with the Settings class 
below.

------------------------------------------------------------
"""


# --- Startup (runs at import time) ---
# Defines version info, imports modules, connects to RayStation (2024/2025),
# and retrieves current case, patient, plan, and examination if available.

#Startup news for current version
news = [
        "v0.2.6 - Added image preview of detected artefact in checks",
        "v0.2.6 - Added additional descriptions of checks tests",
        "v0.2.7 - Added check for minimum MUs per spot",
        "v0.2.7 - Added overview panel on checks",
        "v0.2.8 - Added 9-beam test scheme",
        "v0.2.9 - Added check for spots in field size"
        ]
version_number = "0.2.9"
raystation_version = ""

#Imports
import re, os, queue, threading, pydicom
import tkinter as tk
import numpy as np
from datetime import datetime
from matplotlib.figure import Figure
from matplotlib.colors import ListedColormap
from tkinter import ttk, font, messagebox, filedialog
from math import floor, degrees, cos, sin, radians, acos, ceil, sqrt
from typing import List, Tuple, Optional, Iterable, Callable, Dict, Literal, Any
from scipy.ndimage import sobel
from dataclasses import dataclass, field
from copy import deepcopy
from pydicom.uid import generate_uid
from PIL import Image, ImageTk
from io import BytesIO


#Attempt connection to raystation
try:
    try:
        import connect as cc
        raystation_version = "2024"
        print("Raystation v2024 connected")
    except:
        import raystation as cc
        raystation_version = "2025"
        print("Raystation v2025 connected")
    try:
        rs_case = cc.get_current("Case")
        rs_patient = cc.get_current("Patient")
    except:
        print("No patient open or unable to determine")
        rs_case = None
        rs_patient = None
    try:
        rs_plan = cc.get_current("Plan")
        rs_examination = cc.get_current("Examination")
    except:
        print("No plan open or unable to determine")
        rs_plan = None
        rs_examination = None
except:
    print("Raystation not connected")
    messagebox.showerror("Error", "Raystation not connected")
    rs_case = None
    rs_patient = None

class Color_scheme():
    """
    Centralized UI color palette.
    
    Provides all colors used throughout the application's interface, including
    window backgrounds, buttons, frames, separators, comboboxes, progress bars,
    and status/action buttons. All widgets reference this class to ensure a
    consistent visual theme.
    """

    def __init__(self):
        #Window
        self.window_background = "#181818"
        self.window_foreground = "#f0f0f0"
        self.window_separator = "#1f1f1f"
        #Standard button
        self.button_background = "#3a3a3a"
        self.button_foreground = "#ffffff"
        self.button_background_hover = "#8a8a8a"
        self.button_foreground_hover = "#ffffff"
        #Frames
        self.content_background = "#343434"
        self.content_foreground = "#f0f0f0"
        self.contentsub_background = "#bbbbbb"
        self.contentsub_foreground = "#000000"
        self.contentinterior_background = "#888888"
        self.contentinterior_foreground = "#000000"
        #Header/special
        self.header1_label_foreground = "#ffff00"
        #Separators
        self.separator_background = "#ffffff"
        self.separator_background_2025 = "#00b4d8"
        self.separator_internal_background = "#3a3a3a"
        self.separator_table_background = "#000000"
        self.separator_tablelight_background = "#888888"
        #Combobox
        self.combobox_foreground = "#181818"
        self.combobox_background = "#ffffff"
        #Progressbar
        self.progressbar_background = "#343434"
        self.progressbar_foreground = "#4caf50"
        #Color buttons
        self.start_background = "#50cc50"
        self.start_foreground = "#000000"
        self.start_background_hover = "#50ff50"
        self.start_foreground_hover = "#000000"
        self.stop_background = "#cc5050"
        self.stop_foreground = "#000000"
        self.stop_background_hover = "#ff5050"
        self.stop_foreground_hover = "#000000"
        self.warning_background = "#cccc50"
        self.warning_foreground = "#000000"
        self.warning_background_hover = "#ffff50"
        self.warning_foreground_hover = "#000000"

class Settings():
    """
    Central configuration class for the application.
    
    This class defines the main settings used throughout the script. External
    users who need to adjust behavior should generally avoid modifying any
    setting marked as 'application'. Instead, review settings in the following
    order:
    
        1. Check the Settings class (__init__). Only edit non‑application settings.
        2. Review study‑specific settings in study_protocols.
        3. Review clinical goal definitions in ROI_goals.
        4. Review plan‑checking settings in Checks.
        5. Review planning‑related settings in Planning (__init__).
    
    These locations cover all configurable behavior in the script.
    """
    
    def __init__(self, root: tk.Tk, zoom_mode: str = "normal"):
        """Stores and applies various application and functional settings"""
        
        self.raystation_imports_folder = r"//Client/R$/Dicom_RS_klinisk" #Set to standard raystation import folder
        self.current_monitor = 0 #No good way to solve monitor detection at this time. Do not change this value!
        
        #Application window and screen scaling settings
        self.application_window_settings: dict[int | float] = {
            "default_app_height":1200,              #Base application design height
            "default_app_width":2000,               #Base application design width
            "default_screen_height":1440,           #Default screen for base application
            "default_screen_width":2560,            #Default screen for base application
            "widget_scaling_factor":1,              #Default zoom of widgets
            "text_scaling_factor":1,                #Default zoom of text
            "text_scaling_factor_fullscreen":1.2,   #Default zoom of text when fullscreen mode
            }
        
        #Settings for the plan check module
        self.plan_check_settings: dict[str, str | int | float] = {
            "artefact_detection_threshold": 50,      #Number of voxels detected before a warning is given, and preview is rendered
            "artefact_detection_min_slice_threshold": 4, #Number of voxels in a single slice required for rendering
            "artefact_detection_max_slice_threshold": 100, #Number of voxels in a single slice, before marking as major deviation
            "artefact_detection_gradient_threshold": 400000, #The sobel gradient that will trigger detection (think that HU/cm is about 25-50 times smaller)
            "artefact_detection_lower_HU_threshold": -1300, #The lower HU limit for automatic detection trigger
            "artefact_detection_upper_HU_threshold": 3300, #The upper HU limit for automatic detection trigger
            "beam_energy_layer_maximum_range": 115,       #The maximum deliverable range of energies (in MeV) for a single beam
            "beam_minimum_MUs_per_spot": 2.0,             #The minimum deliverable MUs per spot
            "beam_minimum_MUs_per_spot_relative_margin": 1.05,  #The margin between deliverable and warning for minimum MUs.
            "beam_field_size_width": 25, #The field size width
            "beam_field_size_height": 25, #The field size height
            "beam_field_size_halfwidth_limit": 12.9, #The field size width maximum for machine
            "beam_field_size_halfheight_limit": 12.9, #The field size height maximum for machine
            }
        
        #CBCT lookup table: 
            #Add additional treatment machines to the keys and primary proton-ct to the value. This will assign the CT-calibration curve (value) to the CBCT-series.
        self.cbct_image_convertion_lookup: dict[str, str] = {
            "SB9_2025": "HBEHUSAKMF03CT",
            "SB10_2025":"HBEHUSAKMF03CT",
            }
        
        #4DCT lookup table:
            #Add additional CT-units to the keys and a loopup regex to the value.
            #Detection: Use this to check if a series from the CT contains a description which would indicate its a 4DCT
        self.detection_4dct_description_lookup_regex: dict[str, str] = {
            "HBEHUSAKMF03CT":r"(?i)^(?=[^%]*%[^%]*$).*4d.*" #Check for exactly one %-sign, and check for 4d in description
            }
            #Naming: When the CT (key) is detected, the regex is used to get the phase (from the description) for naming purposes.
        self.naming_4dct_description_lookup_regex: dict[str, str] = {
            "HBEHUSAKMF03CT":r"(?i)(\d+)%", #Grab phase value in front of %-sign
            }
        
        #Apply scaling calculations
        self.set_scaling(root, zoom_mode)
        
    def set_scaling(self, root: tk.Tk, zoom_mode: str):
        """Sets the appropriate window/widget/text scaling"""
        
        #Screen scaling
        base_height = self.application_window_settings.get("default_app_height")
        base_width = self.application_window_settings.get("default_app_width")
        default_screen_height = self.application_window_settings.get("default_screen_height")
        default_screen_width = self.application_window_settings.get("default_screen_width")
        self.screen_height = root.winfo_screenheight()
        self.screen_width = root.winfo_screenwidth()
        self.screen_scaling = min(self.screen_height / default_screen_height, self.screen_width / default_screen_width)
        self.scale_for_fullscreen = round(0.9 / (min(base_width / (self.screen_scaling * default_screen_width), base_height / (self.screen_scaling * default_screen_height)))/self.screen_scaling,2)
        #Zooming on app restart
        match zoom_mode:
            case "max":
                self.text_scaling_factor = self.application_window_settings.get("text_scaling_factor_fullscreen") * self.scale_for_fullscreen
                self.widget_scaling_factor = self.scale_for_fullscreen
                root.attributes("-fullscreen", True)
                self.fullscreen = True
            case "normal":
                self.text_scaling_factor = self.application_window_settings.get("text_scaling_factor")
                self.widget_scaling_factor = self.application_window_settings.get("widget_scaling_factor")
                self.fullscreen = False
            case _: #Other cases
                self.text_scaling_factor = self.application_window_settings.get("text_scaling_factor")
                self.widget_scaling_factor = self.application_window_settings.get("widget_scaling_factor")
                self.fullscreen = False
        
        self.window_height = self.scale(base_height)
        self.window_width = self.scale(base_width)
        self.window_corner_top = int((self.screen_height / 2) - (self.window_height / 2))
        self.window_corner_left = int((self.screen_width / 2) - (self.window_width / 2))
        
        self.combo_font = font.Font(root=root, family="Helvetica", size=self.scale(16,True))
        self.combointerior_font = font.Font(root=root, family="Helvetica", size=self.scale(10,True))
        
    def shift_app(self, root: tk.Tk):
        """Shifts app to the right (left to right), only works if left monitor is main"""
        
        match self.current_monitor:
            case 0:
                root.attributes("-fullscreen", False)
                root.geometry(f"{self.window_width}x{self.window_height}+{self.window_corner_left+self.screen_width}+{self.window_corner_top}")
                self.current_monitor = 1
            case 1:
                root.attributes("-fullscreen", False)
                root.geometry(f"{self.window_width}x{self.window_height}+{self.window_corner_left}+{self.window_corner_top}")
                self.current_monitor = 0
    
    
    def scale(self, number: int, isText: bool = False) -> int:
        """Scales widgets to screen- and app size"""
        
        if isText:
            return int(floor(number * self.screen_scaling * self.text_scaling_factor))
        else:
            return int(floor(number * self.screen_scaling * self.widget_scaling_factor))
    
    
    def draw_HUS_logo(self, frame, colors: Color_scheme):
        """Draws the logo of 'Helse Vest'"""
        
        size=self.scale(80)
        canvas = tk.Canvas(frame, width=size, height=size, bg=colors.content_background, highlightthickness=0)
        r = size // 8  # circle radius
        s = size // 3  # spacing
        cx, cy = size // 2, size // 2
        
        positions = [(-s, 0), (0, -s), (0, 0), (s, 0), (0, s)]
        colors = ["#0b4a7d"] + ["#74bdf2"] * 4
        
        for (dx, dy), color in zip(positions, colors):
            x, y = cx + dx, cy + dy
            canvas.create_oval(x - r, y - r, x + r, y + r, fill=color, outline="black")
            
        canvas.pack(side="right", padx=self.scale(10))
    
    
    def toggle_buttons(self, widgets):
        """
        Call to toggle a frame/widget's visibility
        Used by navigation menu.
        """
        
        if hasattr(widgets, "winfo_ismapped"):
            widgets = (widgets,)
        for w in widgets:
            if w.winfo_ismapped():
                w.grid_remove()
            else:
                w.grid()



class study_protocols():
    """
    Container for study‑specific planning settings.
    
    Holds prescription data and clinical goal definitions that override
    default template settings when planning. Units are Gy/cm/cc unless
    otherwise specified.

    """

    def __init__(self):
        self.plan_prescription: dict[str, dict[str, int | float]] = {
            "ENLUCA study - Boost":{"dose":"None", "fractions":33, "target":"CTV_66"}
            }
        self.target_objectives: dict[str, dict[str, dict[str | int | float]]] = {
            "ENLUCA study - Boost":{
                "CTV_66":{"min":{"weight":3000, "dose":66, "robust":True}},
                "PTV_66":{"max":{"weight":10000, "dose":105, "robust":True}},
                "CTV-IGTVp":{"max":{"weight":1500, "dose":80},
                             "dfo":{"weight":1,"high":80,"low":67,"distance":0.5}},
                "IGTVp_95":{"mineud":{"weight":3000, "dose":92, "robust":True},
                            "maxeud":{"weight":1000, "dose":95}},
                "IGTVn_74":{"mineud":{"weight":3000, "dose":72, "robust":True},
                            "maxeud":{"weight":1000, "dose":74}},
                "IGTVn_66":{"min":{"weight":3000, "dose":66, "robust":True},
                            "max":{"weight":1000, "dose":66.5}},
                "zRing":{"max":{"weight":10000, "dose":62.7}},
                },
            }
        self.target_goals: dict[str, dict[str, dict[str, int | list[dict[str, int | str | list[int | str]]]]]] = {
            #StudyProtocol:{Roi:{ab | goals}}
            "ENLUCA study - Boost":{
                "CTV_66":{
                    "goals":[
                        {"priority":1, "type":"V62.7", "compare":"AtLeast", "tolerance":"100%", "secondary":"98%", "template":["EN"]},
                        {"priority":1, "type":"D100%", "compare":"AtLeast", "tolerance":62.7, "template":["EN"]},
                        {"priority":1, "type":"D98%", "compare":"AtLeast", "tolerance":62.7, "template":["EN"]},
                    ]},
                "IGTVp_95":{
                    "goals":[
                        {"priority":1, "type":"Dmean", "compare":"AtLeast", "tolerance":90, "template":["EN"]},
                        {"priority":1, "type":"Dmean", "compare":"AtMost", "tolerance":95, "template":["EN"]},
                    ]},
                "IGTVn_74":{
                    "goals":[
                        {"priority":1, "type":"Dmean", "compare":"AtLeast", "tolerance":72, "template":["EN"]},
                        {"priority":1, "type":"Dmean", "compare":"AtMost", "tolerance":74, "template":["EN"]},
                    ]},
                "IGTVn_66":{
                    "goals":[
                        {"priority":1, "type":"Dmean", "compare":"AtLeast", "tolerance":66, "template":["EN"]},
                    ]},
                },
            }
        self.oar_objectives: dict[str, dict[str, dict[str | int]]] = {
            "ENLUCA study - Boost":{
                "Body":{"max":{"weight":10000, "dose":112},
                        "dfo":{"weight":1,"high":66,"low":0,"distance":1}},
                "SpinalCanal":{"max":{"weight":1000, "dose":48.5, "robust":True},
                               "dfo":{"weight":1,"high":66,"low":0,"distance":1}},
                "SpinalCanal_PRV":{"max":{"weight":100, "dose":50, "robust":True}},
                "Heart":{"max":{"weight":1000, "dose":72},
                         "dfo":{"weight":1,"high":66,"low":0,"distance":1}},
                "Esophagus":{"max":{"weight":1000, "dose":69.5},
                             "max2":{"weight":1000, "dose":73, "robust":True},
                             "maxeud":{"weight":0, "dose":16},
                             "dfo":{"weight":1,"high":66,"low":0,"distance":1}},
                "ChestWall":{"max":{"weight":10000, "dose":72},
                             "dfo":{"weight":1,"high":66,"low":0,"distance":1}},
                "Mediastinum":{"max":{"weight":3000, "dose":72},
                               "dfo":{"weight":1,"high":66,"low":0,"distance":1}},
                "ConnectiveTissue":{"max":{"weight":3000, "dose":72}},
                "Trachea":{"max":{"weight":1000, "dose":72},
                           "max2":{"weight":1000, "dose":76, "robust":True},
                           "dfo":{"weight":1,"high":66,"low":0,"distance":1}},
                "Bronchi":{"max":{"weight":1000, "dose":69.5},
                           "max2":{"weight":1000, "dose":76, "robust":True},
                           "dfo":{"weight":1,"high":66,"low":0,"distance":1}},
                "Aorta":{"max":{"weight":1000, "dose":72},
                         "max2":{"weight":1000, "dose":76, "robust":True},
                         "dfo":{"weight":1,"high":66,"low":0,"distance":1}},
                "BrachialPlexus":{"max":{"weight":8000, "dose":58}},
                "Lungs-IGTV":{"dfo":{"weight":1,"high":66,"low":0,"distance":1},
                              "maxeud":{"weight":0, "dose":10}},
                "Skin":{"dfo":{"weight":1,"high":66,"low":0,"distance":1}},
                },
            }
        self.oar_goals: dict[str, dict[str, dict[str | int | float]]] = {
            }

class ROI_goals():
    """
    Container for clinical goal definitions for ROIs.
    Stores:
        abbreviations : Mapping of short codes to templates.
        targets       : Goal definitions for target structures, including dose
                        constraints, priorities, and template applicability.
        oars          : Goal definitions for organs at risk, including dose and
                        volume constraints.
    Units are Gy/cm/cc unless otherwise specified.
    """
    def __init__(self):
        self.abbreviations: dict[str, str] = {
            "H":"Head & Neck",
            "C":"CNS",
            "PT":"PROTECT study",
            "E":"Esophagus",
            "TC":"Total CNS",
            "EN":"ENLUCA study",
            }
        self.targets: dict[str, dict[str, int | list[dict[str, int | str]]]] = {
            "GTV":{"goals":[{"priority":1, "type":"D99.9%", "tolerance":"95%", "template":["C","H"]},
                            {"priority":1, "type":"V95%", "tolerance":"99.9%", "secondary":"99.5%", "template":["C","H"]},
                            ]},
            "SCRIPT_CTV_HIGHEST":{"goals":[{"priority":1, "type":"D99%", "tolerance":"95%"},
                                           {"priority":1, "type":"V95%", "tolerance":"99%", "secondary":"98%"}]},
            "SCRIPT_CTV_NOT_HIGHEST":{"goals":[{"priority":1, "type":"D98%", "tolerance":"95%"},
                                               {"priority":1, "type":"V95%", "tolerance":"98%"}]},
            }
        self.oars: dict[str, dict[str, int | list[dict[str, int | str | list[int | str]]]]] = {
            "Aorta":{"ab":3, "goals":[{"priority":1, "type":"D1cc", "tolerance":74, "secondary":78, "defaultfx":33, "validfx":[33], "template":["EN"]}]},
            "Brain":{"ab":2, "goals":[{"priority":3, "type":"D0.03", "tolerance":68, "defaultfx":34, "validfx":[30,35], "template":["H"]}, 
                                      {"priority":3, "type":"D1", "tolerance":58, "defaultfx":34, "validfx":[30,35], "template":["H"]},
                                      {"priority":3, "type":"V30", "tolerance":"50%", "defaultfx":34, "validfx":[30,35], "template":["H"]}]},
            "Brain_c_CTV_BrSt":{"ab":2, "goals":[{"priority":3, "type":"Dmean", "tolerance":30, "defaultfx":30, "validfx":[28,33], "template":["C"]},
                                                 {"priority":3, "type":"D50%", "tolerance":30, "defaultfx":30, "validfx":[28,33], "template":["C"]},
                                                 {"priority":3, "type":"V30", "tolerance":"50%", "defaultfx":30, "validfx":[28,33], "template":["C"]}]},
            "BODY":{"goals":[{"priority":1, "type":"D0.03", "tolerance":"107%", "secondary":"110%", "template":["C", "H"]},
                             {"priority":1, "type":"D2", "tolerance":"107%", "template":["C", "H"]},
                             {"priority":1, "type":"D0.03", "tolerance":115, "defaultfx":33, "validfx":[33], "template":["EN"]}]},
            "BowelBag":{"ab":3, "goals":[{"priority":3, "type":"D0.03", "tolerance":54, "defaultfx":30, "validfx":[25,33], "template":["E"]},
                                         {"priority":3, "type":"V45", "tolerance":"195cc", "defaultfx":30, "validfx":[25,33], "template":["E"]}]},
            "BrachialPlexus":{"ab":2, "goals":[{"priority":1, "type":"D0.03", "tolerance":60, "defaultfx":33, "validfx":[33], "template":["EN"]}]},
            "BrainStem":{"ab":2, "goals":[{"priority":1, "type":"D0.03", "tolerance":54, "defaultfx":34, "validfx":[30,35], "template":["H"]},
                                          {"priority":1, "type":"D0.03", "tolerance":54, "defaultfx":30, "validfx":[28,33], "template":["C"]}]},
            "BrainStem_PRV":{"ab":2, "goals":[{"priority":1, "type":"D0.03", "tolerance":60, "defaultfx":34, "validfx":[30,35], "template":["H"]},
                                              {"priority":1, "type":"D0.03", "tolerance":63, "defaultfx":30, "validfx":[28,33], "template":["C"]}]},
            "BrainStemCore":{"ab":2, "goals":[{"priority":1, "type":"D0.03", "tolerance":54, "defaultfx":34, "validfx":[30,35], "template":["H"]},
                                              {"priority":1, "type":"D0.03", "tolerance":54, "defaultfx":30, "validfx":[28,33], "template":["C"]}]},
            "BrainStemSurface":{"ab":2, "goals":[{"priority":1, "type":"D0.03", "tolerance":60, "defaultfx":34, "validfx":[30,35], "template":["H"]},
                                                 {"priority":1, "type":"D0.03", "tolerance":60, "defaultfx":30, "validfx":[28,33], "template":["C"]}]},
            "BrainStemSurface_PRV":{"ab":2, "goals":[{"priority":1, "type":"D0.03", "tolerance":63, "defaultfx":34, "validfx":[30,35], "template":["H"]},
                                                     {"priority":1, "type":"D0.03", "tolerance":63, "defaultfx":30, "validfx":[28,33], "template":["C"]}]},
            "Bronchi":{"ab":2, "goals":[{"priority":1, "type":"D0.03", "tolerance":74, "secondary":78, "defaultfx":33, "validfx":[33], "template":["EN"]}]},
            "BuccalMucosa_L":{"ab":3, "goals":[{"priority":4, "type":"Dmean", "tolerance":30, "defaultfx":34, "validfx":[30,35], "template":["H"]}]},
            "BuccalMucosa_R":{"ab":3, "goals":[{"priority":4, "type":"Dmean", "tolerance":30, "defaultfx":34, "validfx":[30,35], "template":["H"]}]},
            "Carotid_L":{"ab":3, "goals":[{"priority":4, "type":"D0.03", "tolerance":40, "defaultfx":34, "validfx":[30,35], "template":["H"]}]},
            "Carotid_R":{"ab":3, "goals":[{"priority":4, "type":"D0.03", "tolerance":40, "defaultfx":34, "validfx":[30,35], "template":["H"]}]},
            "Chestwall":{"ab":3, "goals":[{"priority":1, "type":"D1", "tolerance":74, "defaultfx":33, "validfx":[33], "template":["EN"]}]},
            "Cochlea_L":{"ab":3, "goals":[{"priority":3, "type":"Dmean", "tolerance":32, "secondary":45, "defaultfx":34, "validfx":[30,35], "template":["H"]},
                                          {"priority":3, "type":"V55", "tolerance":"5%", "defaultfx":34, "validfx":[30,35], "template":["H"]},
                                          {"priority":3, "type":"Dmean", "tolerance":32, "secondary":45, "defaultfx":30, "validfx":[28,33], "template":["C"]}]},
            "Cochlea_L_PRV":{"ab":3, "goals":[{"priority":3, "type":"Dmean", "tolerance":50, "defaultfx":34, "validfx":[30,35], "template":["H"]},
                                          {"priority":3, "type":"V60", "tolerance":"5%", "defaultfx":34, "validfx":[30,35], "template":["H"]}]},
            "Cochlea_R":{"ab":3, "goals":[{"priority":3, "type":"Dmean", "tolerance":32, "secondary":45, "defaultfx":34, "validfx":[30,35], "template":["H"]},
                                          {"priority":3, "type":"V55", "tolerance":"5%", "defaultfx":34, "validfx":[30,35], "template":["H"]},
                                          {"priority":3, "type":"Dmean", "tolerance":32, "secondary":45, "defaultfx":30, "validfx":[28,33], "template":["C"]}]},
            "Cochlea_R_PRV":{"ab":3, "goals":[{"priority":3, "type":"Dmean", "tolerance":50, "defaultfx":34, "validfx":[30,35], "template":["H"]},
                                          {"priority":3, "type":"V60", "tolerance":"5%", "defaultfx":34, "validfx":[30,35], "template":["H"]}]},
            "Cornea_L":{"ab":3, "goals":[{"priority":2, "type":"D0.03", "tolerance":30, "secondary":50, "defaultfx":30, "validfx":[28,33], "template":["C"]}]},
            "Cornea_L_PRV":{"ab":3, "goals":[{"priority":2, "type":"D0.03", "tolerance":35, "defaultfx":30, "validfx":[28,33], "template":["C"]}]},
            "Cornea_R":{"ab":3, "goals":[{"priority":2, "type":"D0.03", "tolerance":30, "secondary":50, "defaultfx":30, "validfx":[28,33], "template":["C"]}]},
            "Cornea_R_PRV":{"ab":3, "goals":[{"priority":2, "type":"D0.03", "tolerance":35, "defaultfx":30, "validfx":[28,33], "template":["C"]}]},
            "ConnectiveTissue":{"ab":3, "goals":[{"priority":1, "type":"D1cc", "tolerance":74, "secondary":78, "defaultfx":33, "validfx":[33], "template":["EN"]}]},
            "Cricopharyngeus":{"ab":3, "goals":[{"priority":3, "type":"Dmean", "tolerance":30, "defaultfx":34, "validfx":[30,35], "template":["H"]}]},
            "Esophagus":{"ab":3, "goals":[{"priority":3, "type":"Dmean", "tolerance":30, "defaultfx":34, "validfx":[30,35], "template":["H"]},
                                          {"priority":3, "type":"D1cc", "tolerance":70, "secondary":74, "defaultfx":33, "validfx":[33], "template":["EN"]}]},
            "Esophagus_C":{"ab":3, "goals":[{"priority":3, "type":"Dmean", "tolerance":30, "defaultfx":34, "validfx":[30,35], "template":["H"]}]},
            "Eye_L":{"ab":2, "goals":[{"priority":2, "type":"D0.03", "tolerance":30, "defaultfx":30, "validfx":[28,33], "template":["C"]}]},
            "Eye_R":{"ab":2, "goals":[{"priority":2, "type":"D0.03", "tolerance":30, "defaultfx":30, "validfx":[28,33], "template":["C"]}]},
            "Eye_L_PRV":{"ab":2, "goals":[{"priority":2, "type":"D0.03", "tolerance":35, "defaultfx":30, "validfx":[28,33], "template":["C"]}]},
            "Eye_R_PRV":{"ab":2, "goals":[{"priority":2, "type":"D0.03", "tolerance":35, "defaultfx":30, "validfx":[28,33], "template":["C"]}]},
            "Eye_LA":{"ab":3, "goals":[{"priority":2, "type":"D0.03", "tolerance":30, "defaultfx":34, "validfx":[30,35], "template":["H"]}]},
            "Eye_LA_PRV":{"ab":3, "goals":[{"priority":2, "type":"D0.03", "tolerance":35, "defaultfx":34, "validfx":[30,35], "template":["H"]}]},
            "Eye_LP":{"ab":3, "goals":[{"priority":2, "type":"D0.03", "tolerance":45, "defaultfx":34, "validfx":[30,35], "template":["H"]}]},
            "Eye_LP_PRV":{"ab":3, "goals":[{"priority":2, "type":"D0.03", "tolerance":50, "defaultfx":34, "validfx":[30,35], "template":["H"]}]},
            "Eye_RA":{"ab":3, "goals":[{"priority":2, "type":"D0.03", "tolerance":30, "defaultfx":34, "validfx":[30,35], "template":["H"]}]},
            "Eye_RA_PRV":{"ab":3, "goals":[{"priority":2, "type":"D0.03", "tolerance":35, "defaultfx":34, "validfx":[30,35], "template":["H"]}]},
            "Eye_RP":{"ab":3, "goals":[{"priority":2, "type":"D0.03", "tolerance":45, "defaultfx":34, "validfx":[30,35], "template":["H"]}]},
            "Eye_RP_PRV":{"ab":3, "goals":[{"priority":2, "type":"D0.03", "tolerance":50, "defaultfx":34, "validfx":[30,35], "template":["H"]}]},
            "Heart":{"ab":3, "goals":[{"priority":3, "type":"Dmean", "tolerance":26, "secondary":30, "defaultfx":30, "validfx":[25,33], "template":["E"]},
                                      {"priority":3, "type":"V30", "tolerance":"20%", "secondary":"30%", "defaultfx":30, "validfx":[25,33], "template":["E"]},
                                      {"priority":3, "type":"D1cc", "tolerance":74, "defaultfx":33, "validfx":[33], "template":["EN"]},
                                      {"priority":3, "type":"Dmean", "tolerance":5, "defaultfx":33, "validfx":[33], "template":["EN"]},
                                      {"priority":3, "type":"V25Gy", "tolerance":"50%", "defaultfx":33, "validfx":[33], "template":["EN"]},
                                      {"priority":3, "type":"V40Gy", "tolerance":"30%", "defaultfx":33, "validfx":[33], "template":["EN"]},
                                      {"priority":3, "type":"V50Gy", "tolerance":"20%", "defaultfx":33, "validfx":[33], "template":["EN"]}]},
            "Hippocampi":{"ab":2, "goals":[{"priority":3, "type":"D40%", "tolerance":7.3, "defaultfx":30, "validfx":[28,33], "template":["C"]}]},
            "Hippocampus_L":{"ab":2, "goals":[{"priority":4, "type":"Dmean", "tolerance":10, "defaultfx":30, "validfx":[28,33], "template":["C"]}]},
            "Hippocampus_R":{"ab":2, "goals":[{"priority":4, "type":"Dmean", "tolerance":10, "defaultfx":30, "validfx":[28,33], "template":["C"]}]},
            "Hypothalamus_L":{"ab":2, "goals":[{"priority":4, "type":"Dmean", "tolerance":45, "defaultfx":30, "validfx":[28,33], "template":["C"]}]},
            "Hypothalamus_R":{"ab":2, "goals":[{"priority":4, "type":"Dmean", "tolerance":45, "defaultfx":30, "validfx":[28,33], "template":["C"]}]},
            "Kidney_L":{"ab":3, "goals":[{"priority":3, "type":"Dmean", "tolerance":18, "defaultfx":30, "validfx":[25,33], "template":["E"]},
                                         {"priority":3, "type":"V20", "tolerance":"33%", "defaultfx":30, "validfx":[25,33], "template":["E"]}]},
            "Kidney_R":{"ab":3, "goals":[{"priority":3, "type":"Dmean", "tolerance":18, "defaultfx":30, "validfx":[25,33], "template":["E"]},
                                         {"priority":3, "type":"V20", "tolerance":"33%", "defaultfx":30, "validfx":[25,33], "template":["E"]}]},
            "LacrimalGland_L":{"ab":3, "goals":[{"priority":2, "type":"Dmean", "tolerance":25, "defaultfx":34, "validfx":[30,35], "template":["H"]},
                                                {"priority":2, "type":"Dmean", "tolerance":25, "defaultfx":30, "validfx":[28,33], "template":["C"]}]},
            "LacrimalGland_R":{"ab":3, "goals":[{"priority":3, "type":"Dmean", "tolerance":25, "defaultfx":34, "validfx":[30,35], "template":["H"]},
                                                {"priority":3, "type":"Dmean", "tolerance":25, "defaultfx":30, "validfx":[28,33], "template":["C"]}]},
            "Larynx":{"ab":3, "goals":[{"priority":3, "type":"Dmean", "tolerance":40, "defaultfx":34, "validfx":[30,35], "template":["H"]}]},
            "LarynxG":{"ab":3, "goals":[{"priority":3, "type":"Dmean", "tolerance":40, "defaultfx":34, "validfx":[30,35], "template":["H"]}]},
            "LarynxSG":{"ab":3, "goals":[{"priority":3, "type":"Dmean", "tolerance":40, "defaultfx":34, "validfx":[30,35], "template":["H"]}]},
            "Lens_L":{"ab":1, "goals":[{"priority":3, "type":"D0.03", "tolerance":10, "defaultfx":30, "validfx":[28,33], "template":["C"]},
                                       {"priority":3, "type":"Dmean", "tolerance":5, "defaultfx":30, "validfx":[28,33], "template":["C"]}]},
            "Lens_R":{"ab":1, "goals":[{"priority":3, "type":"D0.03", "tolerance":10, "defaultfx":30, "validfx":[28,33], "template":["C"]},
                                       {"priority":3, "type":"Dmean", "tolerance":5, "defaultfx":30, "validfx":[28,33], "template":["C"]}]},
            "Lips":{"ab":3, "goals":[{"priority":4, "type":"Dmean", "tolerance":20, "defaultfx":34, "validfx":[30,35], "template":["H"]}]},
            "Liver":{"ab":3, "goals":[{"priority":3, "type":"Dmean", "tolerance":25, "secondary":30, "defaultfx":30, "validfx":[25,33], "template":["E"]},
                                      {"priority":3, "type":"V30", "tolerance":"20%", "secondary":"33%", "defaultfx":30, "validfx":[25,33], "template":["E"]},
                                      {"priority":3, "type":"V20", "tolerance":"30%", "defaultfx":30, "validfx":[25,33], "template":["E"]}]},
            "Lungs":{"ab":3, "goals":[{"priority":1, "type":"Dmean", "tolerance":20, "defaultfx":30, "validfx":[25,33], "template":["E"]},
                                      {"priority":1, "type":"V40", "tolerance":"10%", "defaultfx":30, "validfx":[25,33], "template":["E"]},
                                      {"priority":1, "type":"V30", "tolerance":"15%", "defaultfx":30, "validfx":[25,33], "template":["E"]},
                                      {"priority":1, "type":"V20", "tolerance":"20%", "defaultfx":30, "validfx":[25,33], "template":["E"]},
                                      {"priority":1, "type":"V10", "tolerance":"40%", "defaultfx":30, "validfx":[25,33], "template":["E"]},
                                      {"priority":3, "type":"V5", "tolerance":"50%", "secondary":"65%", "defaultfx":30, "validfx":[25,33], "template":["E"]},
                                      {"priority":2, "type":"Dmean", "tolerance":20, "defaultfx":33, "validfx":[33], "template":["EN"]},
                                      {"priority":2, "type":"V5Gy", "tolerance":"55%", "defaultfx":33, "validfx":[33], "template":["EN"]},
                                      {"priority":2, "type":"V20", "tolerance":"35%", "defaultfx":33, "validfx":[33], "template":["EN"]}]},
            "Mandible":{"ab":3, "goals":[{"priority":2, "type":"D0.03", "tolerance":72, "defaultfx":34, "validfx":[30,35], "template":["H"]}]},
            "OpticChiasm":{"ab":2, "goals":[{"priority":2, "type":"D0.03", "tolerance":54, "defaultfx":34, "validfx":[30,35], "template":["H"]},
                                            {"priority":2, "type":"D0.03", "tolerance":55, "defaultfx":30, "validfx":[28,33], "template":["C"]}]},
            "OpticChiasm_PRV":{"ab":2, "goals":[{"priority":2, "type":"D0.03", "tolerance":60, "defaultfx":34, "validfx":[30,35], "template":["H"]},
                                                {"priority":2, "type":"D0.03", "tolerance":60, "defaultfx":30, "validfx":[28,33], "template":["C"]}]},
            "OpticNerve_L":{"ab":2, "goals":[{"priority":2, "type":"D0.03", "tolerance":54, "defaultfx":34, "validfx":[30,35], "template":["H"]},
                                             {"priority":2, "type":"D0.03", "tolerance":55, "defaultfx":30, "validfx":[28,33], "template":["C"]}]},
            "OpticNerve_L_PRV":{"ab":2, "goals":[{"priority":2, "type":"D0.03", "tolerance":60, "defaultfx":34, "validfx":[30,35], "template":["H"]},
                                                 {"priority":2, "type":"D0.03", "tolerance":60, "defaultfx":30, "validfx":[28,33], "template":["C"]}]},
            "OpticNerve_R":{"ab":2, "goals":[{"priority":2, "type":"D0.03", "tolerance":54, "defaultfx":34, "validfx":[30,35], "template":["H"]},
                                             {"priority":2, "type":"D0.03", "tolerance":55, "defaultfx":30, "validfx":[28,33], "template":["C"]}]},
            "OpticNerve_R_PRV":{"ab":2, "goals":[{"priority":2, "type":"D0.03", "tolerance":60, "defaultfx":34, "validfx":[30,35], "template":["H"]},
                                                 {"priority":2, "type":"D0.03", "tolerance":60, "defaultfx":30, "validfx":[28,33], "template":["C"]}]},
            "OralCavity":{"ab":3, "goals":[{"priority":3, "type":"Dmean", "tolerance":30, "defaultfx":34, "validfx":[30,35], "template":["H"]}]},
            "Parotid_L":{"ab":3, "goals":[{"priority":3, "type":"Dmean", "tolerance":20, "secondary":26, "defaultfx":34, "validfx":[30,35], "template":["H"]}]},
            "Parotid_R":{"ab":3, "goals":[{"priority":3, "type":"Dmean", "tolerance":20, "secondary":26, "defaultfx":34, "validfx":[30,35], "template":["H"]}]},
            "Pituitary":{"ab":3, "goals":[{"priority":3, "type":"Dmean", "tolerance":20, "defaultfx":34, "validfx":[30,35], "template":["H"]},
                                          {"priority":3, "type":"Dmean", "tolerance":20, "secondary":45, "defaultfx":30, "validfx":[28,33], "template":["C"]}]},
            "PCM_Inf":{"ab":3, "goals":[{"priority":3, "type":"Dmean", "tolerance":55, "defaultfx":34, "validfx":[30,35], "template":["H"]}]},
            "PCM_Mid":{"ab":3, "goals":[{"priority":3, "type":"Dmean", "tolerance":55, "defaultfx":34, "validfx":[30,35], "template":["H"]}]},
            "PCM_Sup":{"ab":3, "goals":[{"priority":3, "type":"Dmean", "tolerance":55, "defaultfx":34, "validfx":[30,35], "template":["H"]}]},
            "PharynxConstr":{"ab":3, "goals":[{"priority":3, "type":"Dmean", "tolerance":55, "defaultfx":34, "validfx":[30,35], "template":["H"]}]},
            "PVZ":{"ab":2, "goals":[{"priority":1, "type":"D0.03", "tolerance":52, "secondary":54, "defaultfx":28, "validfx":[28], "template":["C"]},
                                    {"priority":1, "type":"D0.03", "tolerance":54, "secondary":56, "defaultfx":30, "validfx":[30], "template":["C"]}]},
            "Retina_L":{"ab":3, "goals":[{"priority":2, "type":"D0.03", "tolerance":45, "defaultfx":30, "validfx":[28,33], "template":["C"]},]},
            "Retina_L_PRV":{"ab":3, "goals":[{"priority":2, "type":"D0.03", "tolerance":50, "defaultfx":30, "validfx":[28,33], "template":["C"]}]},
            "Retina_R":{"ab":3, "goals":[{"priority":2, "type":"D0.03", "tolerance":45, "defaultfx":30, "validfx":[28,33], "template":["C"]}]},
            "Retina_R_PRV":{"ab":3, "goals":[{"priority":2, "type":"D0.03", "tolerance":50, "defaultfx":30, "validfx":[28,33], "template":["C"]}]},
            "Skin":{"ab":3, "goals":[{"priority":4, "type":"D0.03", "tolerance":25, "secondary":45, "defaultfx":34, "validfx":[30,35], "template":["H"]},
                                     {"priority":4, "type":"D0.03", "tolerance":25, "secondary":45, "defaultfx":30, "validfx":[28,33], "template":["C"]},
                                     {"priority":4, "type":"V25", "tolerance":0.03, "defaultfx":30, "validfx":[28,33], "template":["C", "EN"]}]},
            "SpinalCanal":{"ab":2, "goals":[{"priority":1, "type":"D0.03", "tolerance":45, "defaultfx":30, "validfx":[25,33], "template":["E"]},
                                            {"priority":1, "type":"D0.03", "tolerance":50, "defaultfx":33, "validfx":[33], "template":["EN"]}]},
            "SpinalCord":{"ab":2, "goals":[{"priority":1, "type":"D0.03", "tolerance":45, "secondary":50, "defaultfx":34, "validfx":[30,35], "template":["H"]},
                                           {"priority":1, "type":"D0.03", "tolerance":45, "defaultfx":30, "validfx":[28,33], "template":["C"]}]},
            "SpinalCord_PRV":{"ab":2, "goals":[{"priority":1, "type":"D0.03", "tolerance":50, "secondary":54, "defaultfx":34, "validfx":[30,35], "template":["H"]},
                                               {"priority":1, "type":"D0.03", "tolerance":50, "defaultfx":30, "validfx":[28,33], "template":["C"]}]},
            "Stomach":{"ab":3, "goals":[{"priority":3, "type":"Dmean", "tolerance":45, "defaultfx":30, "validfx":[25,33], "template":["E"]},
                                        {"priority":3, "type":"D0.03", "tolerance":54, "defaultfx":30, "validfx":[25,33], "template":["E"]}]},
            "SubmandGland_L":{"ab":3, "goals":[{"priority":3, "type":"Dmean", "tolerance":35, "secondary":39, "defaultfx":34, "validfx":[30,35], "template":["H"]}]},
            "SubmandGland_R":{"ab":3, "goals":[{"priority":3, "type":"Dmean", "tolerance":35, "secondary":39, "defaultfx":34, "validfx":[30,35], "template":["H"]}]},
            "ThyroidGland":{"ab":3, "goals":[{"priority":3, "type":"Dmean", "tolerance":40, "defaultfx":34, "validfx":[30,35], "template":["H"]}]},
            "Trachea":{"ab":3, "goals":[{"priority":3, "type":"D1cc", "tolerance":74, "secondary":78, "defaultfx":33, "validfx":[33], "template":["EN"]}]},
            }


class Tooltip: 
    """
    A hover‑activated tooltip.
    Displays a small popup with optional header and text when the mouse
    hovers over the given widget for the specified delay.
    
    Parameters:
        widget : Tk widget the tooltip is attached to.
        text   : Main tooltip text.
        header : Optional title shown above the text.
        delay  : Hover time in milliseconds before showing the tooltip.
    """
    def __init__(self, widget, text: str, header: str = None, delay: int = 500):
        self.widget = widget
        self.text = text 
        self.header = header
        self.delay = delay
        self.tip_window = None
        self.after_id = None
        widget.bind("<Enter>", self.on_enter)
        widget.bind("<Leave>", self.on_leave)
        widget.bind("<Motion>", self.on_motion)
        self.bold_font = ("TkDefaultFont", 10, "bold")
    def on_enter(self, event=None):
        self.schedule()
    def on_motion(self, event=None):
        self.schedule()
    def on_leave(self, event=None):
        self.cancel()
        self.hide_tooltip()
    def schedule(self):
        self.cancel()
        self.after_id = self.widget.after(self.delay, self.show_tooltip)
    def cancel(self):
        if self.after_id is not None:
            self.widget.after_cancel(self.after_id)
            self.after_id = None
    def show_tooltip(self, event=None):
        if self.tip_window is not None:
            return
        x = self.widget.winfo_rootx() + self.widget.winfo_width() + 10
        y = self.widget.winfo_rooty() # + self.widget.winfo_height() + 10
        self.tip_window = tk.Toplevel(self.widget)
        self.tip_window.wm_overrideredirect(True) # no window border
        self.tip_window.wm_geometry(f"+{x}+{y}")
        if self.header != None:
            label = tk.Label(self.tip_window, text=self.header, font=self.bold_font, background="#ffffe0", relief="solid", borderwidth=1, padx=5, pady=3, justify="left")
            label.pack(fill="x")
        label = tk.Label(self.tip_window, text=self.text, background="#ffffe0", relief="solid", borderwidth=1, padx=5, pady=3, justify="left", anchor="w")
        label.pack(fill="x") 
    def hide_tooltip(self, event=None):
        if self.tip_window:
            self.tip_window.destroy()
            self.tip_window = None

class StepProgressBar(ttk.Frame):
    """
    A step‑based progress bar widget.
    
    This widget displays progress as the current step out of a total number of steps.
    Call update(step, steps) to update the bar. Step=0 means the bar is empty, and
    step=steps means the bar is full.
    
    If sub_enable is True, fractional progress between steps is allowed for finer
    stepping. In that case, call update(step, steps, sub_enable=True,
    sub_index=sub_index, sub_steps=sub_steps). Sub_index=0 corresponds to the
    previous full step, while sub_index=sub_steps corresponds to the full current
    step. Intermediate values interpolate linearly between the two.
    
    The displayed status text can be changed at any time using set_status(). The
    text remains visible until explicitly changed.
    
    Call clear() to hide the progress bar and reset its state. This is useful when
    the operation finishes or when cleaning up after an exception.
    """

    def __init__(self, parent, colors: Color_scheme, settings: Settings, status="Loading", width=1000, height=8, sub_enable=True, **kwargs):
        super().__init__(parent, **kwargs)
        self.colors = colors
        self.settings = settings
        self.sub_enable = sub_enable
        self.status = status
        self.configure(style="ProgressBar.TFrame")
        self.width = self.settings.scale(width)
        self.height = self.settings.scale(height)
        self.background = self.colors.content_background
        self.foreground = self.colors.header1_label_foreground
        self.grid_columnconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=0)
        self.grid_columnconfigure(2, weight=1)
        # Setup
        self.status_text = tk.Variable(value = "")
        self.status_label = ttk.Label(self, textvariable=self.status_text, style="ProgressBar.TLabel", width=self.settings.scale(60), anchor="e") #10/e
        self.status_label.grid(row=0, column=0, sticky="e", padx=self.settings.scale(5))
        self.canvas = tk.Canvas(self, height=self.height, highlightthickness=0, bd=0, bg=self.background)
        self.canvas.grid(row=0, column=1, sticky="ew")
        self.bg_rect = self.canvas.create_rectangle(0, 0, self.width, self.height, fill=self.background, width=0)
        self.fg_rect = self.canvas.create_rectangle(0, 0, 0, self.height, fill=self.foreground, width=0)
        self.progress_text = tk.Variable(value = "")
        self.progress_label = ttk.Label(self, textvariable=self.progress_text, style="ProgressBar.TLabel", width=self.settings.scale(60), anchor="w")
        self.progress_label.grid(row=0, column=2, sticky="w", padx=self.settings.scale(5))
        self._fraction = 0.0
        self.canvas.bind("<Configure>", lambda e: self._redraw_fraction())
        # Internal state
        self._steps = 0
        self._step = 0
        self._sub_total = 0
        self._sub_index = 0
        # Start cleared
        self.clear()
    
    def set_status(self, text: str):
        """Update status of process"""
        self.status = text #redundant?? delete?
        self.status_text.set(text)
    
    def _redraw_fraction(self):
        """Redraw foreground rectangle according to fraction"""
        w = self.canvas.winfo_width() or self.width
        self.canvas.coords(self.fg_rect, 0, 0, w * self._fraction, self.height)
        self.progress_text.set(f"{int(100*self._fraction)}%") if self._fraction > 0 else self.progress_text.set("")
    def _set_fraction(self, frac: float):
        self._fraction = max(0.0, min(1.0, frac))
        self._redraw_fraction()
        self.update_idletasks()
    
    def _compute_fraction(self, steps, step, sub, sub_index, sub_total):
        """Compute fraction of total progress"""
        if steps <= 0: return 0.0
        step = max(0, min(steps, step))
        if sub and self.sub_enable and sub_total > 0:
            si = max(0, min(sub_index, sub_total))
            frac = ((step - 1) + si / sub_total) / steps
        else:
            frac = step / steps
        return max(0.0, min(1.0, frac))
    
    def update(self, steps: int, step: int, sub=False, sub_index=0, sub_steps=0):
        """Main update function for progressbar"""
        self._steps = max(0, steps)
        self._step = max(0, step)
        self._sub_total = sub_steps if (sub and self.sub_enable) else 0
        self._sub_index = sub_index if (sub and self.sub_enable) else 0
        # Empty or invalid
        if self._steps == 0 or self._step == 0:
            self._set_fraction(0.0)
            return
        frac = self._compute_fraction(self._steps, self._step, sub, self._sub_index, self._sub_total)
        self._set_fraction(frac)
    
    def clear(self):
        """Reset the state of the progressbar"""
        self._set_fraction(0.0)
        self._steps = 0
        self._step = 0
        self._sub_total = 0
        self._sub_index = 0
        self.status_text.set("")
        self.progress_text.set("")
        self.update_idletasks()

#Placeholder code for an image scroll widget
class ScrollImageWidget(ttk.Frame):
    def __init__(self, parent, images, canvas_width=None, canvas_height=None, *args, **kwargs):
        super().__init__(parent, *args, **kwargs)
        self.images = images
        self.photo = None
        self._last_size = None
        self.index = 0
        self.index = min(self.index, len(self.images) - 1)
        
        # Canvas
        self.canvas = tk.Canvas(self, background="white",
                                width=canvas_width, height=canvas_height)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)
        
        self.image_id = self.canvas.create_image(0, 0, anchor="nw")
        self.after(10, self._fit_and_center_image)#self._update_scrollregion()
        
        # Focus on enter so arrow keys work only while hovered
        self.canvas.bind("<Enter>", self._on_enter)
        self.canvas.bind("<Leave>", self._on_leave)
        
        # Bind wheel only on the canvas (no bind_all)
        self.canvas.bind("<MouseWheel>", self._on_mousewheel)    # Windows/macOS
        self.canvas.bind("<Button-4>", lambda e: (self._change_index(-1), "break")) # X11 wheel
        self.canvas.bind("<Button-5>", lambda e: (self._change_index(1), "break"))

        # Arrow keys (canvas must have focus)
        self.canvas.bind("<Left>", lambda e: (self._change_index(-1), "break"))
        self.canvas.bind("<Right>", lambda e: (self._change_index(1), "break"))
        
        #Label
        self.label = ttk.Label(self, text="", anchor="center")
        self.label.grid(row=1, column=0, pady=2)
        self.grid_rowconfigure(1, weight=0)

        
    def _on_enter(self, event):
        self.canvas.focus_set()
        
    def _on_leave(self, event):
        try:
            self.canvas.master.focus_set()
        except Exception:
            pass
        
    def _on_mousewheel(self, event):
        if event.delta > 0: # Positive = wheel up
            self._change_index(-1)
        else:
            self._change_index(1)
            
        return "break" #Halts scroll propagation
            
    def _change_index(self, step):
        if not self.images:
            return
        self.index = (self.index + step) % len(self.images)
        self._fit_and_center_image()
        self._update_label()
        
        return "break"
        
    def _update_scrollregion(self):
        # Update canvas scrollregion to current image size
        if self.image_id is None:
            return
        img = self.images[self.index]
        self.canvas.config(scrollregion=(0, 0, img.width(), img.height()))
        # optional: center image if canvas larger than image
        self.after(10, self._fit_and_center_image)
        
    def _fit_and_center_image(self):
        # Center the image in the canvas if there is extra space
        cw = self.canvas.winfo_width()
        ch = self.canvas.winfo_height()
        img = self.images[self.index]
        iw, ih = img.size
        if cw <= 1: return
        
        #Compute height from aspect ratio
        aspect = ih / iw
        adjusted_canvas_height = int(cw * aspect)
        if self._last_size != (cw, adjusted_canvas_height):
            self.canvas.config(height=adjusted_canvas_height)
            self._last_size = (cw, adjusted_canvas_height)

        #Resize
        scale = max(cw / iw, adjusted_canvas_height / ih) #Computing scale factor to preserve aspect ratio
        new_w = int(iw * scale)
        new_h = int(ih * scale)
        resized_img = img.resize((new_w, new_h))
        self.photo = ImageTk.PhotoImage(resized_img)
        self.canvas.itemconfig(self.image_id, image=self.photo)
        
        #Center
        x = max((cw - new_w) // 2, 0)
        y = max((ch - new_h) // 2, 0)
        self.canvas.coords(self.image_id, x, y)
    
    def _update_label(self):
        if not self.images:
            self.label.config(text="No images")
        else:
            self.label.config(text=f"Slice {self.index + 1} / {len(self.images)}")



#This class provides checks of treatment plans. Each 'StatusCheck' is used for one spesific check as spesified in the "Checks" class.
class StatusCheck(ttk.Frame):
    color_map = {1: "#0000ff", 2: "#00ff00", 3: "#ffff00", 4: "#ffca50", 5: "#ff0000",6: "#eeeeee"}
    inactive_color = "gray10"
    dot_char = "\u25cf"   #solid circle U+25CF ●
    max_lights = 6
    result_Comment = {1: "Information", 2: "Passed", 3: "Warning", 4:"Caution", 5: "Fail", 6: "N/A", 56: "Error", 12: "Conditional pass"}
    
    def __init__(self, parent: tk.Frame, extra_frame: tk.Frame, scale: Settings.scale, colors: Color_scheme, 
                 testname: str, light: int, result: str, reference: str = "", comment: str = "", short_comment: str = "", test_description: str = "",
                 viewer_images=None, viewer_start_index=0, *args, **kwargs): 
        super().__init__(parent, *args, **kwargs)
        self.parent = parent
        self.extra_frame = extra_frame
        self.testname = testname
        self.light = int(light)
        self.result = result
        self.reference = reference
        self.comment = comment
        self.short_comment = short_comment
        self.test_description = test_description
        self.scale = scale
        self.name_width = 40
        self.comment_width = 30
        self.configure(style="ContentSub.TFrame")
        self.viewer_photos = viewer_images
        self.viewer_start_index = viewer_start_index

        
        # Layout: three columns
        self.columnconfigure(0, weight=0)
        self.columnconfigure(1, weight=1)  # comment expands
        self.columnconfigure(2, weight=0)
        
        # right: lights container
        lights_frame = ttk.Frame(self, style="ContentSub.TFrame")
        lights_frame.grid(row=0, column=2, sticky="e", padx=self.scale(6))
        
        # Name label
        self.mono = font.Font(root=self, family="Consolas", size=scale(12))
        name_lbl = ttk.Label(self, text=f"{self.testname}:", anchor="w", font=self.mono, foreground=colors.contentsub_foreground, background=colors.contentsub_background)
        name_lbl.grid(row=0, column=0, sticky="w", padx=self.scale(8), pady=self.scale(2))
        name_lbl.configure(width=self.name_width)
        
        # Comment / result comment column
        comment_text = f"{self.result_Comment[light]}"
        if len(short_comment) > 0: comment_text = comment_text + f" [{short_comment}]"
        comment_lbl = ttk.Label(self, text=comment_text, anchor="w", font= self.mono, foreground=colors.contentsub_foreground, background=colors.contentsub_background)
        comment_lbl.grid(row=0, column=1, sticky="ew", padx=self.scale(6), pady=self.scale(2))
        comment_lbl.configure(width=self.comment_width)
        
        self.dot_size = self.scale(20)
        self.dot_font = ("Segoe UI Symbol", self.dot_size)  # choose a font that renders U+25CF well
        for i in range(1, self.max_lights + 1):
            if str(i) in str(self.light):
                foreground_color = self.color_map[i]
            else:
                foreground_color = self.inactive_color
            lbl = ttk.Label(lights_frame, text=self.dot_char, font=self.dot_font, foreground=foreground_color, background=colors.contentsub_background)
            lbl.pack(side="left", padx=self.scale(1))
            lbl.bind("<Button-1>", self.show_details)
        
        # clickable whole row
        for w in (self, name_lbl, comment_lbl, lights_frame):
            w.bind("<Button-1>", self.show_details)
            try:
                w.configure(cursor="hand2")
            except Exception:
                pass
            
    #Opens additional information in the extra frame on the right
    def show_details(self, Event=None):
        try:
            for w in self.extra_frame.winfo_children():
                w.destroy()
            _reset_frame(self.extra_frame)
            self.extra_frame.grid_columnconfigure(0, weight=1)
            
            pad = {"padx": self.scale(8), "pady": self.scale(6)}
            ttk.Label(self.extra_frame, text=self.testname, style="Header1.TLabel").grid(row=0, column=0, sticky="w", **pad)
            label1 = ttk.Label(self.extra_frame, text=self.comment, justify="left", style="Content.TLabel")
            label1.grid(row=1, column=0, sticky="ew", **pad)
            label1.bind("<Configure>", lambda e: label1.config(wraplength=e.width))
            ttk.Separator(self.extra_frame, orient="horizontal", style="InternalSeparator.TSeparator").grid(row=2, column=0, sticky="ew", padx=self.scale(4), pady=self.scale(4))
            if self.result:
                label2 = ttk.Label(self.extra_frame, text=f"Result: \n{self.result}", justify="left", style="Content.TLabel")
                label2.grid(row=3, column=0, sticky="ew", **pad)
                label2.bind("<Configure>", lambda e: label2.config(wraplength=e.width))
                ttk.Separator(self.extra_frame, orient="horizontal", style="InternalSeparator.TSeparator").grid(row=4, column=0, sticky="ew", padx=self.scale(4), pady=self.scale(4))
            if self.reference: 
                label3 = ttk.Label(self.extra_frame, text=f"Reference: \n{self.reference}", justify="left", style="Content.TLabel")
                label3.grid(row=5, column=0, sticky="ew", **pad)
                label3.bind("<Configure>", lambda e: label3.config(wraplength=e.width))
                ttk.Separator(self.extra_frame, orient="horizontal", style="InternalSeparator.TSeparator").grid(row=6, column=0, sticky="ew", padx=self.scale(4), pady=self.scale(4))
            
            #Image viewer, if applicable
            if self.viewer_photos:
                self.extra_frame.grid_rowconfigure(8, weight=1)
                label4 = ttk.Label(self.extra_frame, text="Detection images:", justify="left", style="Content.TLabel")
                label4.grid(row=7, column=0, sticky="ew", **pad)
                label4.bind("<Configure>", lambda e: label4.config(wraplength=e.width))
                viewer = ScrollImageWidget(self.extra_frame, self.viewer_photos)
                viewer.grid(row=8, column=0, sticky="nsew", padx=self.scale(6), pady=self.scale(6))
            
                # Jump to best slice
                viewer.index = min(self.viewer_start_index, len(self.viewer_photos) - 1)
                viewer._change_index(0)
                ttk.Separator(self.extra_frame, orient="horizontal", style="InternalSeparator.TSeparator").grid(row=9, column=0, sticky="ew", padx=self.scale(4), pady=self.scale(4))
            else:
                self.extra_frame.grid_rowconfigure(8, weight=0)
            
            #If test description is available
            if self.test_description:
                label5 = ttk.Label(self.extra_frame, text=f"Test description: \n{self.test_description}", justify="left", style="Content.TLabel")
                label5.grid(row=10, column=0, sticky="ew", **pad)
                label5.bind("<Configure>", lambda e: label5.config(wraplength=e.width))
                ttk.Separator(self.extra_frame, orient="horizontal", style="InternalSeparator.TSeparator").grid(row=11, column=0, sticky="ew", padx=self.scale(4), pady=self.scale(4))

        except Exception as e:
            print(e)

class Checks():
    """
    This class contains the code for each test for treatment plans. Results are displayed using the 'StatusCheck' class.
    """
    def __init__(self, progressbar: StepProgressBar, colors: Color_scheme):
        self.progressbar = progressbar
        self.templates = ["Brain", "Brain - Extended", "Head and Neck", "Head and Neck - Extended", "Total CNS axis", "Total CNS axis - Extended"]
        self.colors=colors
    
    def create_status_summary_frame(self, parent):
        """
        Create a summary frame with status counters. Should be placed on top of all checks
        Returns: ttk.Frame - Frame containing status labels and counters.
        """
        frame = tk.Frame(parent, bg=self.colors.content_background)
    
        # Store counters
        self._status_counts = {i: 0 for i in range(1, 7)}
        self._status_labels = {}
        self._status_counter_labels = {}
    
        status_names = {1: "Info", 2: "Passed", 3: "Warning", 4: "Caution", 5: "Fail", 6: "N/A"}
    
        # configure columns equally
        for col in range(6):
            frame.grid_columnconfigure(col, weight=1)
    
        for i in range(1, 7):
            col = i - 1
            container = tk.Frame(frame, bg=self.colors.content_background)
            container.grid(row=0, column=col, sticky="nsew", padx=5, pady=2)
            container.grid_columnconfigure(0, weight=1)
            container.grid_columnconfigure(1, weight=1)
    
            # Label and counter
            lbl = ttk.Label(container, text=f"{status_names[i]}: ", style="Content.TLabel", anchor="e")
            lbl.configure(foreground="gray50")
            lbl.grid(row=0, column=0, sticky="e")
            counter_lbl = ttk.Label(container, text="0", style="Content.TLabel", anchor="w", width=4)
            counter_lbl.configure(foreground="gray50")
            counter_lbl.grid(row=0, column=1, sticky="w")
    
            self._status_labels[i] = lbl
            self._status_counter_labels[i] = counter_lbl
    
        return frame
    
    def update_status_summary(self, status_value: int):
        """
        Update summary counters based on status. Accepts single digit status only.
        Parameters: status_value : int - Status value (1–6) corresponding to StatusCheck.light
        """
    
        if status_value not in self._status_counts: 
            if "1" in str(status_value): 
                status_value = 1
            elif "5" in str(status_value): 
                status_value = 5
            else:
                return
    
        # Increment count
        self._status_counts[status_value] += 1
        count = self._status_counts[status_value]
    
        # Update label text
        lbl = self._status_counter_labels[status_value]
        lbl.config(text=str(count))
    
        # Apply highlighting if count > 0
        if count > 0: self._apply_status_color(status_value)

    
    def _apply_status_color(self, status_value):
        """
        Apply color to label and counter when value > 0
        """
    
        color_map = {
            1: "#4da6ff",   # blue
            2: "#00cc66",   # green
            3: "#ffcc00",   # yellow
            4: "#ff9900",   # orange
            5: "#ff3333",   # red
            6: "#ffffff",   # white
        }
    
        color = color_map.get(status_value, "gray50")
    
        self._status_labels[status_value].configure(foreground=color)
        self._status_counter_labels[status_value].configure(foreground=color)


        
    def doseplanning(self, main_frame: tk.Frame, extra_frame: tk.Frame, settings: Settings, colors: Color_scheme()):
        #Clear old content
        for widget in main_frame.winfo_children():
            widget.destroy()
        for widget in extra_frame.winfo_children():
            widget.destroy()
        self.scale = settings.scale
        self.colors = colors
        self.settings = settings
        
        #Setup frames
        self.main_frame = main_frame
        self.main_frame.rowconfigure(0, weight=0) #Selection
        self.main_frame.rowconfigure(1, weight=0) #Separator
        self.main_frame.rowconfigure(2, weight=1) #Template content
        self.main_frame.grid_columnconfigure(0, weight=1)
        self.extra_frame = extra_frame
        self.extra_frame.grid_columnconfigure(0, weight=1)
        self.extra_frame.grid_rowconfigure(0, weight=1)
        self.plan_frame = tk.Frame(main_frame, bg=colors.content_background)
        self.plan_frame.grid(row=0, column=0, sticky="nsew")
        self.separator1 = ttk.Separator(main_frame, orient="horizontal", style="InternalSeparator.TSeparator")
        self.separator1.grid(row=1, column=0, padx=self.scale(10), pady=self.scale(10), sticky="ew")
        self.content_frame = ScrollableFrame(main_frame, colors, invisible_scrollbar=False)
        self.content_frame.grid(row=2, column=0, sticky="nsew")
        self.information_frame = ScrollableFrame(extra_frame, colors, invisible_scrollbar=False)
        self.information_frame.grid(row=0, column=0, sticky="nsew")
        
        #Title
        self.title_label = ttk.Label(self.plan_frame, text="Doseplanning Checks", style="Header1.TLabel")
        self.title_label.grid(row=0, column=0, padx=self.scale(5), pady=self.scale(5), sticky="w")
        
        #Defocus for the combobox
        def on_select_defocus(event):
            event.widget.selection_clear()
        
        #Plan selection
        self.plan_title_label = ttk.Label(self.plan_frame, text="Plan name:", style="Content.TLabel")
        self.plan_title_label.grid(row=1, column=0, padx=self.scale(5), pady=self.scale(5), sticky="e")
        self.plan_name = tk.Variable()
        self.plan_names = []
        if rs_case:
            self.plan_list = rs_case.TreatmentPlans
        else:
            self.plan_list = []
        for plan in self.plan_list:
            self.plan_names.append(plan.Name)
        self.plan_name_combobox = ttk.Combobox(self.plan_frame,style="Combobox1.TCombobox",textvariable=self.plan_name, values=self.plan_names, width=self.scale(50), state="readonly")
        self.plan_name_combobox.configure(font=self.settings.combo_font)
        self.plan_name_combobox.grid(row=1, column=1, padx=self.scale(5), pady=self.scale(5), sticky="ew")
        self.plan_name_combobox.bind("<<ComboboxSelected>>", on_select_defocus)
        try:
            self.plan_name_combobox.set(rs_plan.Name)
        except:
            print("No plan loaded")
        self.check_button = ttk.Button(self.plan_frame, style="ButtonContent.TButton", text="Run checks", command=lambda: self.tps_plan_checks())
        self.check_button.grid(row=1, column=2, padx=self.scale(5), pady=self.scale(5), sticky="ew")
        
        #Template selection
        self.template_label = ttk.Label(self.plan_frame, text="Select template (optional):", style="Content.TLabel")
        self.template_label.grid(row=2, column=0, padx=self.scale(5), pady=self.scale(5), sticky="e")
        self.template_name = tk.Variable()
        self.template_combobox = ttk.Combobox(self.plan_frame, style="Combobox1.TCombobox", textvariable=self.template_name, values=self.templates, width=self.scale(50), state="readonly")
        self.template_combobox.configure(font=self.settings.combo_font)
        self.template_combobox.grid(row=2, column=1, padx=self.scale(5), pady=self.scale(5), sticky="ew")
        self.template_combobox.bind("<<ComboboxSelected>>", on_select_defocus)
    
    #For plan checks 
    def tps_plan_checks(self, checks: str = "all"):
        #Clear old content
        for widget in self.content_frame.inner_frame.winfo_children():
            widget.destroy()
        for widget in self.information_frame.inner_frame.winfo_children():
            widget.destroy()
        self.selected_template = self.template_name.get()
        
        #Show results of a failed check
        def raise_check_error(self, testname, except_msg):
            frame = StatusCheck(self.content_frame.inner_frame, self.information_frame.inner_frame, self.scale, self.colors, testname=testname, light=56, result=except_msg, comment="The test resulted in an unexpected error. Check description below.")
            frame.pack(anchor="n", fill="x", pady=self.scale(5), padx=self.scale(5))
        
        #Get common values from the plan before starting the check process.
        try:
            self.progressbar.set_status("Preparing checks")
            self.progressbar.update(steps=4, step=0) #TEMP preparing data
            self.selected_plan = rs_case.TreatmentPlans[self.plan_name.get()]
            self.RangeShifterIDs = {"7f452822-050c-414d-aaee-f4bcfee6cc90":3, "e4bf885d-d601-424c-aa11-9265a00e6805":5}
            self.number_of_fractions = self.selected_plan.BeamSets[0].FractionationPattern.NumberOfFractions
            self.primary_prescription = self.selected_plan.BeamSets[0].Prescription.PrimaryPrescriptionDoseReference.DoseValue
            self.selected_plan.SetCurrent()
            self.examination = cc.get_current("Examination")
            self.rois = {}
            self.rois_overwritten = {}
            self.rois_markers = {}
            self.rois_table = {}
            self.progressbar.update(steps=4, step=1) #TEMP preparing data
            rs_patient.Save()
            
            for roi in self.selected_plan.BeamSets[0].DependentSubStructureSet.RoiStructures:
                roi_name = roi.OfRoi.Name
                roi_hascontours = roi.HasContours()
                roi_type = roi.OfRoi.Type
                roi_material = roi.OfRoi.RoiMaterial
                self.rois[roi_name] = [roi, roi_hascontours, roi_type, roi_material]
                
                #Overwritten rois
                if roi.OfRoi.RoiMaterial or roi.OfRoi.Name.lower() in ["zxlips", "zklips", "zartefakt", "zartefact", "zimplant", 
                                                                       "implantat", "zmetal", "zmarkør", "zmarkers", "zmarker", "zmarkør (1)", 
                                                                       "zmarkers (1)", "zmarker (1), beekley, zdentalimplant"] or any(substring in roi.OfRoi.Name.lower() for substring in ["implant", "artefa", "zmark", "clips"]):
                    self.rois_overwritten[roi_name] = [roi, roi_hascontours, roi_type, roi_material]
                #Markers
                if roi.OfRoi.Name.lower() in ["zmarkør", "zmarkers", "zmarker", "zmarkør (1)", "zmarkers (1)", "zmarker (1)"]:
                    self.rois_markers[roi_name] = [roi, roi_hascontours, roi_type, roi_material]
                #Table
                if roi.OfRoi.Name in ["0kVueBase", "0kVueBase_Match", "1kVueLong", "1kVueMarkers", "0kVueBase (1)", "0kVueBase_Match (1)", "1kVueLong (1)", "1kVueMarkers (1)"]:
                    self.rois_table[roi_name] = [roi, roi_hascontours, roi_type, roi_material]
            self.progressbar.update(steps=4, step=2) #TEMP preparing data
            
            #Isodose 20
            self.isodose20 = None
            if "Extended" in self.selected_template:
                try:
                    self.isodose20 = rs_case.PatientModel.CreateRoi(Name=_unique_name(base="zzScriptTemp_IDL_20", existing=[name for name in self.rois.keys()]), Color="Pink", Type="Control")
                    self.isodose20.CreateRoiGeometryFromDose(DoseDistribution=self.selected_plan.TreatmentCourse.TotalDose, ThresholdLevel=0.2*self.primary_prescription)
                    self.isodose20 = rs_case.PatientModel.StructureSets[self.examination.Name].RoiGeometries[self.isodose20.Name]
                except Exception as e:
                    messagebox.showerror("Existing 20% ISO", "There already exists an 20% ISOdose structure! \nDelete [zzScriptTemp_IDL_20] and try again!")
                    print(e)
            
            self.progressbar.update(steps=4, step=3) #TEMP preparing data
            
            #CT
            self.CtData = self.selected_plan.BeamSets[0].GetPlanningExamination()
            self.CtData = self.CtData.Series[0].ImageStack
            
            self.progressbar.update(steps=4, step=4) #TEMP preparing data
            
        except Exception as e:
            print("Unable to access plan: ", e)
            self.progressbar.clear() #TEMP preparing data
            
        #Add summary frame
        self.summary_frame = self.create_status_summary_frame(self.content_frame.inner_frame)
        self.summary_frame.pack(anchor="n", fill="x", pady=self.scale(5), padx=self.scale(5))
        
        def new_status_frame(testname: str, light: int = 6, result: str = "", reference: str = "", comment: str = "", short_comment: str = "", test_description: str = "", viewer_images=None, viewer_start_index=0) -> ttk.Frame:
            frame = StatusCheck(self.content_frame.inner_frame, self.information_frame.inner_frame, self.scale, self.colors, 
                                testname=testname, light=light, result=result, reference=reference, comment=comment, 
                                short_comment=short_comment, test_description=test_description, viewer_images=viewer_images, viewer_start_index=viewer_start_index)
            frame.pack(anchor="n", fill="x", pady=self.scale(5), padx=self.scale(5))
            self.update_status_summary(light)
            
            return frame
        
        #Checks have an identifier (e.g. s1, f2, etc) that categories the check. Available checks are functions below. Which checks are ran depends on the template selected.
        #The zero-check (e.g. s0 below) is just a visual label to help categorize the checks in the UI.
        def s0(self, progressbar_step, progressbar_total): #Structure label
            self.progressbar.update(steps=progressbar_total, step=progressbar_step)
            self.structure_checks_label = ttk.Label(self.content_frame.inner_frame, text="Structure checks  ", style="Content.TLabel")
            self.structure_checks_label.pack(anchor="nw", fill="x", pady=(self.scale(5),self.scale(0)), padx=(self.scale(30),self.scale(5)))
        
        def s1(self, progressbar_step, progressbar_total): #Check markers structure
            testname = "s1. Markers structure"
            reference = "If marker exists, check air override. Normally, one marker structure should exist."
            short_comment = "Not found"
            test_description = (
                "This test checks if there are markers, based on a list om standard marker names, and if they are set to air. Only one marker structure should be present.")
            self.progressbar.update(steps=progressbar_total, step=progressbar_step)
            try:
                list_of_results_errors = []
                error_severity = 6 #NA
                if len(self.rois_markers.keys()) > 1:
                    list_of_results_errors.append("Multiple markers in marker list! \n- Check if this is correct")
                    short_comment = "Multiple markers"
                    error_severity = 4
                for name in self.rois_markers.keys():
                    roi = self.rois_markers[name]
                    material = roi[3].OfMaterial if not roi[3] == None else None
                    if material:
                        if material.Name in ["Air", "air"]:
                            list_of_results_errors.append(f"Marker [{name}]: \n- Overwritten to [{material.Name}] \n- Density = [{material.MassDensity}].")
                            if error_severity == 6: 
                                error_severity = 2
                                short_comment = ""
                        else:
                            list_of_results_errors.append(f"Marker [{name}]: \n- Not overwritten to air! \n- Material = [{material.Name}] \n- Density = [{material.MassDensity}]")
                            error_severity = 4
                            short_comment = "Marker override"
                    else:
                        list_of_results_errors.append(f"Marker [{name}]: \n- Missing material override.")
                        error_severity = 4
                        short_comment = "Marker override"
                result = ""
                if error_severity <= 2 :
                    comment = "Marker override ok"
                    reference = ""
                    if not len(list_of_results_errors) == 0:
                        result += "".join([f"{error}\n\n" for error in list_of_results_errors])
                        result = result[:-2]
                elif error_severity < 6:
                    comment = "Unexpected marker setup"
                    result += "".join([f"{error}\n\n" for error in list_of_results_errors])
                    result = result[:-2]
                else:
                    comment = "Marker structure not found! \nCheck naming or structure"
                    error_severity = 4
                    reference = "Typical naming: \n- zMarkør \n- zMarkers \n- zMarker"
                new_status_frame(testname=testname, light=error_severity, result=result, reference=reference, comment=comment, short_comment=short_comment, test_description=test_description)
            except Exception as except_msg:
                raise_check_error(self, testname, except_msg)
        
        def s2(self, progressbar_step, progressbar_total): #Check table structures
            testname = "s2. Table structures"
            short_comment = ""
            reference = "0kVueBase:\n- Density = 0.108"
            test_description = (
                "This test checks if the table structure is correctly set up, with number of structures, names and densities.")
            
            self.progressbar.update(steps=progressbar_total, step=progressbar_step)
            try:
                list_of_results_errors = []
                error_severity = 6 #NA
                if len(self.rois_table.keys()) > 4:
                    list_of_results_errors.append(f"List of table structures is too long!: \n- Incorrect number of structures! \n-- Length = [{len(self.rois_table.keys())}] \n-- Should be 4! \nCheck that no structures interfer with the table")
                    error_severity = 4
                for name in self.rois_table.keys():
                    roi = self.rois_table[name]
                    material = roi[3].OfMaterial if not roi[3] == None else None
                    roi_type = roi[2]
                    match name:
                        case string if "0kVueBase_Match" in string: #Allows for possible (1) suffix
                            if not roi_type == "Control":
                                list_of_results_errors.append(f"Table structure [{name}]: \n- Incorrect type of structure! \n- Type = [{roi_type}] \n- Should be type Control!")
                                error_severity = 5
                                short_comment = "Incorrect roi-type" if short_comment in ("", "Incorrect roi-type") else "Multiple"
                            if material:
                                error_severity = 5
                                short_comment = "Incorrect density" if short_comment in ("", "Incorrect density") else "Multiple"
                            if not error_severity == 5: error_severity = 2
                        case string if "0kVueBase" in string:
                            if not roi_type == "Control":
                                list_of_results_errors.append(f"Table structure [{name}]: \n- Incorrect type of structure! \n- Type = [{roi_type}] \n- Should be type Control!")
                                error_severity = 5
                                short_comment = "Incorrect roi-type" if short_comment in ("", "Incorrect roi-type") else "Multiple"
                            if not material.MassDensity == 0.108:
                                print(material.MassDensity)
                                list_of_results_errors.append(f"Table structure [{name}]: \n- Wrong density of [{material.MassDensity}]")
                                error_severity = 5
                                short_comment = "Incorrect density" if short_comment in ("", "Incorrect density") else "Multiple"
                            if error_severity != 5:
                                list_of_results_errors.append(f"Table structure [{name}]: \n- Type = [{roi_type}] \n- Density = [{material.MassDensity}]")
                        case string if "1kVueLong" in string:
                            if not roi_type == "Control":
                                list_of_results_errors.append(f"Table structure [{name}]: \n- Incorrect type of structure! \n- Type = [{roi_type}] \n- Should be type Control!")
                                error_severity = 5
                                short_comment = "Incorrect roi-type" if short_comment in ("", "Incorrect roi-type") else "Multiple"
                            if material:
                                list_of_results_errors.append(f"Table structure [{name}]: \n- Should not be overwritten!")
                                error_severity = 5
                                short_comment = "Incorrect density" if short_comment in ("", "Incorrect density") else "Multiple"
                        case string if "1kVueMarkers" in string:
                            if not roi_type == "Control":
                                list_of_results_errors.append(f"Table structure [{name}]: \n- Incorrect type of structure! \n- Type = [{roi_type}] \n- Should be type Control!")
                                error_severity = 5
                                short_comment = "Incorrect roi-type" if short_comment in ("", "Incorrect roi-type") else "Multiple"
                            if material:
                                list_of_results_errors.append(f"Table structure [{name}]: \n- Should not be overwritten!")
                                error_severity = 5
                                short_comment = "Incorrect density" if short_comment in ("", "Incorrect density") else "Multiple"
                        
                result = ""
                if error_severity <= 2 :
                    comment = "Table material and density ok"
                    short_comment = ""
                    reference = ""
                    if not len(list_of_results_errors) == 0:
                        result += "".join([f"{error}\n\n" for error in list_of_results_errors])
                        result = result[:-2]
                elif error_severity < 6:
                    comment = "One or more structures not correct"
                    result += "".join([f"{error}\n\n" for error in list_of_results_errors])
                    result = result[:-2]
                else:
                    comment = "Table structure not found"
                    short_comment = ""
                    error_severity = 6
                    reference = ""
                new_status_frame(testname=testname, light=error_severity, result=result, reference=reference, comment=comment, short_comment=short_comment, test_description=test_description)
            except Exception as except_msg:
                raise_check_error(self, testname, except_msg)
        
        
        def s3(self, progressbar_step, progressbar_total): #Check table structures vs structures with overrides
            testname = "s3. Table structures overlap"
            short_comment, reference = "", ""
            test_description = (
                "This test checks if the table overlaps with any other structure that has material override. There should never be any overlapping structures."
                "Note that the test will not check if the table overlaps with itself.")
            
            self.progressbar.update(steps=progressbar_total, step=progressbar_step, sub=True, sub_index=1, sub_steps=5)
            progressbar_table_index = 1
            try:
                list_of_results_errors = []
                error_severity = 6 #NA
                result = ""
                structureset = rs_case.PatientModel.StructureSets[self.examination.Name]
                
                if self.rois_table and self.rois_overwritten:
                    error_severity = 2
                    detection = False
                    with cc.CompositeAction("Check table overlaps"):
                        for table_roi in self.rois_table.keys():
                            progressbar_table_index += 1
                            self.progressbar.update(steps=progressbar_total, step=progressbar_step, sub=True, sub_index=progressbar_table_index, sub_steps=5)
                            for other_roi in self.rois_overwritten.keys():
                                if other_roi in self.rois_table: continue #Check if override is part of the table
                                if not self.rois_overwritten[other_roi][1]: continue #Check if override is contoured
                                print(f"Check overlap of [{table_roi}] and [{other_roi}]")
                                if _check_roi_overlap(structureset, table_roi, other_roi):
                                    list_of_results_errors.append(f"Table structure [{table_roi}] overlaps with [{other_roi}]!")
                                    detection = True
                    if detection:
                        error_severity = 5
                
                if error_severity <= 2 :
                    comment = "No overlap detected"
                    short_comment = ""
                    reference = ""
                    if not len(list_of_results_errors) == 0:
                        result += "".join([f"{error}\n\n" for error in list_of_results_errors])
                        result = result[:-2]
                elif error_severity < 6:
                    comment = "One or more structures not correct"
                    short_comment = "Detected"
                    result += "".join([f"{error}\n\n" for error in list_of_results_errors])
                    result = result[:-2]
                else:
                    comment = "Table structure not found or no structures has material override"
                    short_comment = ""
                    error_severity = 6
                    reference = ""
                
                new_status_frame(testname=testname, light=error_severity, result=result, reference=reference, comment=comment, short_comment=short_comment, test_description=test_description)
                
            except Exception as except_msg:
                raise_check_error(self, testname, except_msg)
        
        def s4(self, progressbar_step, progressbar_total): #Check artefacts vs overides
            testname = "s4. Contoured artefacts"
            short_comment = ""
            reference = ""
            gradient_threshold = self.settings.plan_check_settings.get("artefact_detection_gradient_threshold", 400000)
            upper_threshold = self.settings.plan_check_settings.get("artefact_detection_upper_HU_threshold", 3300)
            lower_threshold = self.settings.plan_check_settings.get("artefact_detection_lower_HU_threshold", -1300)
            test_description = (
                "This test checks for artefacts that are not contoured with standard naming conventions. The test is sensitive and is likely to detect false positives. "
                f"It works by searching for voxels inside the 20% isodose, marking voxels that have HU outside {lower_threshold}->{upper_threshold}, "
                f"as well as checking the steepness of gradients between adjecent voxels, which is marked when the gradient exceeds approx. {int(gradient_threshold/500)}->{int(gradient_threshold/250)} HU/mm. "
                "Note that the test is likely to mark voxels that are adjacent in the superior/inferior direction, which may require review in the sagital/coronal plane!")
            out_files, out_images, max_slice_index, max_slice_detections = None, None, 0, -1
            
            self.progressbar.update(steps=progressbar_total, step=progressbar_step, sub=True, sub_index=1, sub_steps=5)
            if not "Extended" in self.selected_template:
                comment = "Check was skipped due to template"
                short_comment = "Skipped"
                error_severity = 6
                result = ""
                frame = StatusCheck(self.content_frame.inner_frame, self.information_frame.inner_frame, self.scale, self.colors, testname=testname, light=error_severity, result=result, reference=reference, comment=comment, short_comment=short_comment)
                frame.pack(anchor="n", fill="x", pady=self.scale(5), padx=self.scale(5))
                
            else:
                total_detection_threshold = self.settings.plan_check_settings.get("artefact_detection_threshold", 0)
                minimum_detection_threshold = self.settings.plan_check_settings.get("artefact_detection_min_slice_threshold", 0)
                maximum_detection_threshold = self.settings.plan_check_settings.get("artefact_detection_max_slice_threshold", 200)
                try:
                    img, corner_cm, voxel_cm, nr_vox = ArtefactDetect.extract_image_array_from_stack(self.CtData)
                    self.progressbar.update(steps=progressbar_total, step=progressbar_step, sub=True, sub_index=2, sub_steps=5)
                    list_of_overrides = [rois for rois, has, roitype, material in self.rois_overwritten.values() if has]
                    unhandled_artefacts, cropped_mask, ct_crop, corner_crop_cm = ArtefactDetect.detect_and_segment(
                        RoiOfInterest=self.isodose20, ListOfOverrides=list_of_overrides, 
                        ImageStack=self.CtData, GradientThreshold=gradient_threshold, return_mask=True, UpperThreshold=upper_threshold, LowerThreshold=lower_threshold)
                    self.progressbar.update(steps=progressbar_total, step=progressbar_step, sub=True, sub_index=3, sub_steps=5)
                    print("Detected unhandled artefact voxels: ", unhandled_artefacts)
                    if unhandled_artefacts >= total_detection_threshold:
                        out_files, max_slice_index, max_slice_detections = ArtefactDetect.save_overlay_slices(
                            self.progressbar, image=ct_crop, mask=cropped_mask, slices=None, vmin=-800, vmax=3000, 
                            overlay_color="red", alpha=0.5, voxel_size=voxel_cm, corner_pos=corner_crop_cm, skip_empty=True, 
                            minimum_detection_threshold=minimum_detection_threshold)
                    self.progressbar.update(steps=progressbar_total, step=progressbar_step, sub=True, sub_index=4, sub_steps=5)
                    if out_files:
                        out_images = _convert_mplfigures_to_images(out_files)

                    self.progressbar.update(steps=progressbar_total, step=progressbar_step, sub=True, sub_index=4, sub_steps=5)
                    
                    if unhandled_artefacts <= total_detection_threshold and not max_slice_detections > maximum_detection_threshold:
                        #Minimal artefacts overall and per slice
                        comment = "None or minimal unhandled artefacts found in relevant volume"
                        error_severity = 2
                    elif max_slice_detections > maximum_detection_threshold:
                        comment = "Localized artefact concentration detected. Please review IDL_20."
                        error_severity = 4
                        short_comment = "High concentration"
                    else:
                        comment = "Unhandled artefacts were observed. Please check IDL_20 for undiscovered voxels."
                        error_severity = 3
                        short_comment = "Detected"
                    
                    result = (
                        "Unhandled artefacts found in IDL_20:\n"
                        f"- Total voxels: {unhandled_artefacts}\n"
                        f"- Max voxels in a slice: {max_slice_detections if max_slice_detections > minimum_detection_threshold else 'Not calculated'}")
                    
                    new_status_frame(testname=testname, light=error_severity, result=result, reference=reference, comment=comment, short_comment=short_comment, test_description=test_description, viewer_images=out_images, viewer_start_index=max_slice_index)
                    #patient.Cases[0].PatientModel.RegionsOfInterest[69].EditLoi(Examination, TreatmentCase, LinePoints)
                    
                except Exception as except_msg:
                    raise_check_error(self, testname, except_msg)
        
        def b0(self, progressbar_step, progressbar_total): #Beam label
            self.progressbar.update(steps=progressbar_total, step=progressbar_step)
            self.structure_checks_label = ttk.Label(self.content_frame.inner_frame, text="Beam checks  ", style="Content.TLabel")
            self.structure_checks_label.pack(anchor="nw", fill="x", pady=(self.scale(5),self.scale(0)), padx=(self.scale(30),self.scale(5)))
        
        def b1(self, progressbar_step, progressbar_total): #Check beam names
            testname = "b1. Name"
            reference = "## 000 \n## 000 RS# \n## 000 < 000 \n## 000 < 000 RS#"
            short_comment = ""
            test_description = (
                "This test checks if beam names follow standard naming conventions.")
            try:
                #Parse name of beam to individual components
                def parse_string(s: str):
                    #Pre clean string (BECAUSE PEOPLE ARE NOT CONSISTENT!!! AGRHHHH!!)
                    s = s.replace("RS ", "RS")
                    s = s.replace("<", " < ").replace(">", " > ")
                    s = " ".join(s.split())
                    #Parse
                    parts = [p for p in s.split() if p != "<"]
                    result = [None, None, 0, None]
                    if len(parts) >= 1 and re.match(r"^\d{1,2}$", parts[0]):
                        result[0] = parts[0]
                    if len(parts) >= 2 and re.match(r"^\d{1,3}(?:\.\d)?°?$", parts[1]):
                        result[1] = float(parts[1].replace("°",""))
                    if len(parts) >= 3 and re.match(r"^\d{1,3}(?:\.\d)?°?$", parts[2]):
                        result[2] = float(parts[2].replace("°",""))
                    for p in parts:
                        if re.match(r"^RS\d$", p):
                            result[3] = int(p[2:])
                    return result
                
                #Get list of beam names
                beam_names = [beam.Name for beam in self.selected_plan.BeamSets[0].Beams]
                if not beam_names: return
                
                #Compare names vs properties, then construct results
                list_of_results_errors = []
                list_of_beam_numbers =[]
                error_severity = 2 #Green
                for k, name in enumerate(beam_names, start=1):
                    self.progressbar.update(steps=progressbar_total, step=progressbar_step, sub=True, sub_index=k, sub_steps=len(beam_names))
                    parsed_name = parse_string(name)
                    Gantry_angle = self.selected_plan.BeamSets[0].Beams[name].GantryAngle
                    Couch_angle = self.selected_plan.BeamSets[0].Beams[name].CouchRotationAngle
                    RangeShifterID = self.selected_plan.BeamSets[0].Beams[name].RangeShifterId
                    RangeShifter = -1
                    match RangeShifterID:
                        case 0.0:
                            RangeShifter = None
                        case None:
                            RangeShifter = None
                        case "7f452822-050c-414d-aaee-f4bcfee6cc90":
                            RangeShifter = 3
                        case "e4bf885d-d601-424c-aa11-9265a00e6805":
                            RangeShifter = 5
                    if isinstance(parsed_name[0], int):
                        list_of_results_errors.append(f"Beam [{name}]: \n- Beam number not recognised: \n-- Name {parsed_name[0]}")
                        if error_severity < 3: error_severity = 3
                        short_comment = "Beam number" if short_comment in ("", "Beam number") else "Multiple"
                    else:
                        if parsed_name[0] in list_of_beam_numbers:
                            list_of_results_errors.append(f"Beam [{name}]: \n- Beam number already exists: \n-- Name {parsed_name[0]}")
                            if error_severity < 3: error_severity = 3
                            short_comment = "Beam number" if short_comment in ("", "Beam number") else "Multiple"
                        else:
                            list_of_beam_numbers.append(parsed_name[0])
                    if not float(parsed_name[1]) == Gantry_angle:
                        list_of_results_errors.append(f"Beam [{name}]: \n- Gantry angle not matching: \n-- Name {parsed_name[1]} vs Actual {Gantry_angle}")
                        if error_severity < 3: error_severity = 3
                        short_comment = "Gantry angle" if short_comment in ("", "Gantry angle") else "Multiple"
                    if not parsed_name[2] == Couch_angle:
                        list_of_results_errors.append(f"Beam [{name}]: \n- Couch angle not matching: \n-- Name {parsed_name[2]} vs Actual {Couch_angle}")
                        if error_severity < 3: error_severity = 3
                        short_comment = "Couch angle" if short_comment in ("", "Couch angle") else "Multiple"
                    if not parsed_name[3] == RangeShifter:
                        list_of_results_errors.append(f"Beam [{name}]: \n- Rangeshifter type not matching: \n-- Name {parsed_name[3]} vs Actual {RangeShifter}")
                        if error_severity < 3: error_severity = 3
                        short_comment = "Rangeshifter" if short_comment in ("", "Rangeshifter") else "Multiple"
                    if RangeShifter == -1:
                        list_of_results_errors.append(f"Beam [{name}]: \n- Rangeshifter type not recognised: \n-- ID {RangeShifterID}")
                        if error_severity < 4: error_severity = 4
                        short_comment = "Rangeshifter" if short_comment in ("", "Rangeshifter") else "Multiple"
                result = ""
                if error_severity <= 2 :
                    comment = "All beam names passed!"
                    if not len(list_of_results_errors) == 0:
                        result += "".join([f"{error}\n\n" for error in list_of_results_errors])
                        result = result[:-2]
                    else:
                        result += "".join([f"{name}\n" for name in beam_names])
                        result = result[:-1]
                else:
                    comment = "One or more beams did not pass!"
                    result += "".join([f"{error}\n\n" for error in list_of_results_errors])
                    result = result[:-2]
                new_status_frame(testname=testname, light=error_severity, result=result, reference=reference, comment=comment, short_comment=short_comment, test_description=test_description)
            except Exception as except_msg:
                raise_check_error(self, testname, except_msg)
        
        def b2(self, progressbar_step, progressbar_total): #Check air gap settings
            testname = "b2. Air gap"
            reference = "Rangeshifter: \n- Airgap <2-4-10-15<"
            short_comment = ""
            test_description = (
                "This test checks that the airgap is reasonable, based on the anatomical region and range shifter status of each beam.")
            try:
                #Get list of beam names
                beam_names = [beam.Name for beam in self.selected_plan.BeamSets[0].Beams]
                error_severity = 2
                list_of_results_errors = []
                for x in range(len(beam_names)):
                    self.progressbar.update(steps=progressbar_total, step=progressbar_step, sub=True, sub_index=x+1, sub_steps=len(beam_names))
                    name1 = beam_names[x]
                    airgap = round(self.selected_plan.BeamSets[0].Beams[name1].GetMinAirGap(),2)
                    snoutposision = round(self.selected_plan.BeamSets[0].Beams[name1].SnoutPosition,1)
                    RangeShifterID = self.selected_plan.BeamSets[0].Beams[name1].RangeShifterId
                    RangeShifter = -1
                    match RangeShifterID:
                        case 0.0:
                            RangeShifter = 0
                        case None:
                            RangeShifter = 0
                        case _:
                            RangeShifter = 1
                    if RangeShifter == 1:
                        list_of_results_errors.append(f"Beam [{name1}]: \n- Air gap with RS: \n-- Minimum gap = {airgap}cm")
                        if airgap < 2:
                            if error_severity < 4: error_severity = 4
                        elif 2 <= airgap < 4:
                            if error_severity < 3: error_severity = 3
                        elif 4 <= airgap <= 10:
                            pass
                        elif 10 < airgap < 15:
                            if error_severity < 3: error_severity = 3
                        else:
                            if error_severity < 4: error_severity = 4
                    else:
                        if not snoutposision == 42.1:
                            error_severity = 5
                            list_of_results_errors.append(f"Beam [{name1}]: \n- Snout posision w/o RS: \n-- Snout pos = {snoutposision}cm \n-- Should be 42.1cm")
                        else:
                            list_of_results_errors.append(f"Beam [{name1}]: \n- Snout posision OK")
                result = ""
                if error_severity <= 2 :
                    comment = "All beams passed!"
                    reference = ""
                    if not len(list_of_results_errors) == 0:
                        result += "".join([f"{error}\n\n" for error in list_of_results_errors])
                        result = result[:-2]
                else:
                    comment = ("One or more beams did not pass!")
                    result += "".join([f"{error}\n\n" for error in list_of_results_errors])
                    result = result[:-2]
                new_status_frame(testname=testname, light=error_severity, result=result, reference=reference, comment=comment, short_comment=short_comment, test_description=test_description)
            except Exception as except_msg:
                raise_check_error(self, testname, except_msg)
        
        def b3(self, progressbar_step, progressbar_total): #Check beam separation
            testname = "b3. Separation"
            short_comment = ""
            test_description = (
                "This test checks that the beam separation is greater or equal to recommended levels. For multiple isocenters, iso-shift is checked instead.")
            try:
                #Function for computing angle between two beams
                def beam_angle_between(gantry1: float, couch1: float, gantry2: float, couch2: float) -> float:
                    u = beam_to_vector(gantry1, couch1)
                    v = beam_to_vector(gantry2, couch2)
                    return angle_between_vectors(u, v)
                #Function for converting beams to vectors
                def beam_to_vector(gantry_deg: float, couch_deg: float) -> Tuple[float,float,float]:
                    rotation = radians(couch_deg % 360)
                    elevation = radians(gantry_deg)
                    ce = cos(elevation)
                    x = ce * cos(rotation)
                    y = ce * sin(rotation)
                    z = sin(elevation)
                    return (x, y, z)
                #Function for computing angle between two vectors
                def angle_between_vectors(u: Tuple[float,float,float], v: Tuple[float,float,float]) -> float:
                    """Return angle between unit (or non-unit) vectors u and v, in degrees (0..180)."""
                    dot = u[0]*v[0] + u[1]*v[1] + u[2]*v[2]
                    # clamp for floating point safety
                    dot = max(-1.0, min(1.0, dot))
                    angle_rad = acos(dot)
                    return degrees(angle_rad)
                
                #Get list of beam names
                beam_names = [beam.Name for beam in self.selected_plan.BeamSets[0].Beams]
                
                #Compare angles vs reference, then construct results
                list_of_results_errors = []
                error_severity = 2 #Green
                for x in range(len(beam_names)):
                    self.progressbar.update(steps=progressbar_total, step=progressbar_step, sub=True, sub_index=x+1, sub_steps=len(beam_names))
                    name1 = beam_names[x]
                    Gantry_angle1 = self.selected_plan.BeamSets[0].Beams[name1].GantryAngle
                    Couch_angle1 = self.selected_plan.BeamSets[0].Beams[name1].CouchRotationAngle
                    for y in range(x+1, len(beam_names)):
                        name2 = beam_names[y]
                        Gantry_angle2 = self.selected_plan.BeamSets[0].Beams[name2].GantryAngle
                        Couch_angle2 = self.selected_plan.BeamSets[0].Beams[name2].CouchRotationAngle
                        
                        result = round(beam_angle_between(Gantry_angle1, Couch_angle1, Gantry_angle2, Couch_angle2),1)
                        match self.selected_template:
                            case template if "Total CNS axis" in template:
                                reference = "Passed: 15-19cm \nWarning: < 15cm or 19-20cm \nCaution: 20-25cm"
                                if result < 30.0:
                                    iso1_lng = self.selected_plan.BeamSets[0].Beams[name1].Isocenter.Position["z"]
                                    iso2_lng = self.selected_plan.BeamSets[0].Beams[name2].Isocenter.Position["z"]
                                    iso_diff = round(abs(iso1_lng - iso2_lng),2)
                                    if iso_diff > 25: continue #Skip if too far away
                                    if 15 <= iso_diff <= 19:
                                        list_of_results_errors.append(f"Beam [{name1}]: \n- iso-to-iso [{name2}] : \n-- OK separation = {iso_diff}cm")
                                    elif 12 <= iso_diff < 15 or 19 < iso_diff <= 20:
                                        list_of_results_errors.append(f"Beam [{name1}]: \n- iso-to-iso [{name2}] : \n-- Minor deviation: \n-- Separation = {iso_diff}cm")
                                        if error_severity < 3: error_severity = 3
                                        short_comment = "Check iso-distance"
                                    elif iso_diff < 12 or 20 < iso_diff:
                                        list_of_results_errors.append(f"Beam [{name1}]: \n- iso-to-iso [{name2}] : \n-- Major deviation: \n-- Separation = {iso_diff}cm")
                                        if error_severity < 4: error_severity = 4
                                        short_comment = "Check iso-distance"
                                    
                            case _:
                                if result >= 29.9:
                                    pass
                                elif result >= 24.9:
                                    list_of_results_errors.append(f"Beam [{name1}]: \n- Beam close to [{name2}] : \n-- Separation = {result}°")
                                    if error_severity < 3: error_severity = 3
                                    short_comment = "30-40°" if short_comment in ("", "30-40°") else "Multiple"
                                elif result < 19.9:
                                    list_of_results_errors.append(f"Beam [{name1}]: \n- Beam close to [{name2}] : \n-- Separation = {result}°")
                                    if error_severity < 4: error_severity = 4
                                    short_comment = "<30°" if short_comment in ("", "<30°") else "Multiple"
                                else:
                                    list_of_results_errors.append(f"Beam [{name1}]: \n- Unable to calculate separation! : \n-- Separation = {result}°")
                                    if error_severity < 56: error_severity = 56
                                    short_comment = "Unknown angle"
                            
                result = ""
                if error_severity <= 2 :
                    comment = "All beams passed!"
                    reference = ""
                    if not len(list_of_results_errors) == 0:
                        result += "".join([f"{error}\n\n" for error in list_of_results_errors])
                        result = result[:-2]
                else:
                    comment = ("One or more beams did not pass!" if not "Total CNS axis" in self.selected_template else "Total CNS axis exception, check isocenter distances!")
                    reference = "Passed: \u2265 40° \nWarning: \u2265 30° \nCaution: \u003c 30°"#reference = "Passed: >= 40° \nWarning: >= 30° \nCaution: <30°"
                    result += "".join([f"{error}\n\n" for error in list_of_results_errors])
                    result = result[:-2]
                new_status_frame(testname=testname, light=error_severity, result=result, reference=reference, comment=comment, short_comment=short_comment, test_description=test_description)
            except Exception as except_msg:
                raise_check_error(self, testname, except_msg)
        
        
        def b4(self, progressbar_step, progressbar_total): #Check beam max dose
            testname = "b4. Max contribution"
            reference = "Ok < 67% \nBorderline 67-70% \nHigh 70-75% \nUnacceptable > 75% "
            short_comment = ""
            test_description = (
                "This test checks that the maximum dose contribution of each beam is not unreasonably high. This is to avoid situations where anatomical changes "
                "could cause a large deviation in dose distribution. ")
            try:
                #Get list of beam names
                beam_names = [beam.Name for beam in self.selected_plan.BeamSets[0].Beams]
                
                #Compare names vs properties, then construct results
                list_of_results_errors = []
                error_severity = 2 #Green
                if not "Total CNS axis" in self.selected_template:
                    for k, name in enumerate(beam_names, start=1):
                        self.progressbar.update(steps=progressbar_total, step=progressbar_step, sub=True, sub_index=k, sub_steps=len(beam_names))
                        MaxDoseFromBeam = round(self.selected_plan.BeamSets[0].FractionDose.BeamDoses[k-1].GetDoseStatistic(RoiName="BODY", DoseType="Max"),1)
                        RelativeMaxDoseFromBeam = round(100*self.number_of_fractions*MaxDoseFromBeam/self.primary_prescription,1)
                        if self.number_of_fractions * MaxDoseFromBeam < 0.67 * self.primary_prescription:
                            list_of_results_errors.append(f"Beam [{name}]: \n- Ok max dose: \n-- Maximum dose = {RelativeMaxDoseFromBeam}%")
                        elif self.number_of_fractions * MaxDoseFromBeam < 0.7 * self.primary_prescription:
                            list_of_results_errors.append(f"Beam [{name}]: \n- Somewhat high max dose: \n-- Maximum dose = {RelativeMaxDoseFromBeam}%")
                            if error_severity < 3: 
                                error_severity = 3
                                short_comment = "Max dose contribution"
                        elif self.number_of_fractions * MaxDoseFromBeam < 0.75 * self.primary_prescription:
                            list_of_results_errors.append(f"Beam [{name}]: \n- High max dose: \n-- Maximum dose = {RelativeMaxDoseFromBeam}%")
                            if error_severity < 4: 
                                error_severity = 4
                                short_comment = "High max dose contribution"
                        else:
                            list_of_results_errors.append(f"Beam [{name}]: \n- Very high max dose: \n-- Maximum dose = {RelativeMaxDoseFromBeam}%")
                            if error_severity < 5: 
                                error_severity = 5
                                short_comment = "Unacceptable max dose contribution"
                else:
                    error_severity = 6
                    short_comment = ""
                    reference = ""
                    comment = "Not applicable to Total CNS axis"
                result = ""
                if error_severity <= 2 :
                    comment = "All beam contributions passed!"
                    result += "".join([f"{error}\n\n" for error in list_of_results_errors])
                    result = result[:-2]
                elif error_severity < 6:
                    comment = "One or more beams had high max contributions!"
                    result += "".join([f"{error}\n\n" for error in list_of_results_errors])
                    result = result[:-2]
                new_status_frame(testname=testname, light=error_severity, result=result, reference=reference, comment=comment, short_comment=short_comment, test_description=test_description)
            except Exception as except_msg:
                raise_check_error(self, testname, except_msg)
            
        def b5(self, progressbar_step, progressbar_total): #Check that the range of energies per beam is deliverable
            testname = "b5. Energy layer range"
            energy_threshold = self.settings.plan_check_settings.get("beam_energy_layer_maximum_range")
            reference = f"Deliverable < {energy_threshold} MeV \nUndeliverable > {energy_threshold} MeV"
            short_comment, result, error_severity = "", "", 2
            test_description = (
                "This test checks the energy range of each beam. Due to tuning limitations of the cyclotron, each beam has a limit on the span of energy layers."
                "This limit is based on experience, with a small margin.")
            try:
                #Get list of beam names
                beam_names = [beam.Name for beam in self.selected_plan.BeamSets[0].Beams]
                
                
                #Get energy ranges per beam
                for k, name in enumerate(beam_names, start=1):
                    self.progressbar.update(steps=progressbar_total, step=progressbar_step, sub=True, sub_index=k, sub_steps=len(beam_names))
                    energy_segments = self.selected_plan.BeamSets[0].Beams[k-1].Segments
                    energy_max, energy_min = 0, 1000
                    
                    for segment in energy_segments:
                        segment_energy = segment.NominalEnergy
                        if segment_energy > energy_max: energy_max = segment_energy #update upper range
                        if segment_energy < energy_min: energy_min = segment_energy #update lower range
                    
                    energy_range = round(energy_max - energy_min,1)
                    if energy_range >= energy_threshold: 
                        error_severity = 5
                        beam_status = "Undeliverable"
                    else:
                        beam_status = "Deliverable"
                    result += f"Beam [{name}]:\n - Energies: {round(energy_min,1)}-{round(energy_max,1)} MeV\n - Range: {energy_range} MeV\n - Status: {beam_status}\n\n"
                    
                if error_severity <= 2 :
                    comment = "All beam energy ranges within tolerance!"
                elif error_severity < 6:
                    comment = "One or more beams did not pass!"
                    short_comment = "Undeliverable"
                result = result[:-2]
                new_status_frame(testname=testname, light=error_severity, result=result, reference=reference, comment=comment, short_comment=short_comment, test_description=test_description)
            except Exception as except_msg:
                raise_check_error(self, testname, except_msg)
        
        def b6(self, progressbar_step, progressbar_total): #Minimum MUs
            testname = "b6. Minimum spot MU"
            minimum_MU_threshold = self.settings.plan_check_settings.get("beam_minimum_MUs_per_spot")
            warning_margin = self.settings.plan_check_settings.get("beam_minimum_MUs_per_spot_relative_margin")
            reference = f"Deliverable > {minimum_MU_threshold*warning_margin} MeV \nWarning >= {minimum_MU_threshold} MeV \nUndeliverable < {minimum_MU_threshold} MeV"
            short_comment, result, error_severity = "", "", 2
            test_description = ("This test checks that each spot of each beam delivers the minimum amount of MUs.")
            try:
                #Get list of beam names
                beam_names = [beam.Name for beam in self.selected_plan.BeamSets[0].Beams]
                
                #Get energy ranges per beam
                for k, name in enumerate(beam_names, start=1):
                    self.progressbar.update(steps=progressbar_total, step=progressbar_step, sub=True, sub_index=k, sub_steps=len(beam_names))
                    beam = self.selected_plan.BeamSets[0].Beams[k-1]
                    energy_segments = beam.Segments
                    spot_minimum_MU, spot_weight, spot_energy, spot_number = 1000, 1000, 1000, 0
                    for segment in energy_segments:
                        weights = segment.Spots.Weights
                        for j, weight in enumerate(weights, start=1):
                            if weight < spot_weight:
                                spot_weight = weight
                                spot_energy = segment.NominalEnergy
                                spot_number = j
                    spot_minimum_MU = spot_weight*beam.BeamMU
                    
                    if spot_minimum_MU < minimum_MU_threshold: 
                        error_severity = 5
                        beam_status = "Undeliverable"
                    elif spot_minimum_MU <= minimum_MU_threshold*warning_margin:
                        error_severity = 3
                        beam_status = "Warning"
                    else:
                        beam_status = "Deliverable"
                    result += f"Beam [{name}]:\n - Status: {beam_status}\n - Minimum MU spot:\n\t- Energy: {round(spot_energy,1)} MeV\n\t- Spot#: {spot_number}\n\t- MU: {round(spot_minimum_MU,3)} MU\n\n"
                    
                if error_severity <= 2 :
                    comment = "All beam spot MUs within tolerance!"
                elif error_severity <= 3:
                    comment = "One or more beams are borderline deliverable!"
                    short_comment = "Borderline minimum MU"
                else:
                    comment = "One or more beams did not pass!"
                    short_comment = "Undeliverable"
                if result: result = result[:-2]
                new_status_frame(testname=testname, light=error_severity, result=result, reference=reference, comment=comment, short_comment=short_comment, test_description=test_description)
            except Exception as except_msg:
                raise_check_error(self, testname, except_msg)
        
        def b7(self, progressbar_step, progressbar_total): #Field size
            testname = "b7. Spots in field size"
            beam_field_size_halfwidth = self.settings.plan_check_settings.get("beam_field_size_width")/2
            beam_field_size_halfheight = self.settings.plan_check_settings.get("beam_field_size_height")/2
            beam_field_size_halfwidth_limit = self.settings.plan_check_settings.get("beam_field_size_halfwidth_limit")
            beam_field_size_halfheight_limit = self.settings.plan_check_settings.get("beam_field_size_halfheight_limit")
            reference = f"Deliverable < {beam_field_size_halfwidth*2} cm \nCaution >= {beam_field_size_halfwidth*2} cm \nUndeliverable > {beam_field_size_halfwidth_limit*2} cm \n*Assuming square field size. Non-square field sizes are accounted for in the test."
            short_comment, result, error_severity, spotlist = "", "", 2, []
            test_description = ("This test checks that each spot of each beam is located within the field size.")
            try:
                #Get list of beam names
                beam_names = [beam.Name for beam in self.selected_plan.BeamSets[0].Beams]
                
                #Get energy ranges per beam
                for k, name in enumerate(beam_names, start=1):
                    self.progressbar.update(steps=progressbar_total, step=progressbar_step, sub=True, sub_index=k, sub_steps=len(beam_names))
                    beam = self.selected_plan.BeamSets[0].Beams[k-1]
                    spotlist = []
                    energy_segments = beam.Segments
                    worst_spot_value, worst_spot = 0, {}
                    for segment in energy_segments:
                        positions = segment.Spots.Positions
                        for j, position in enumerate(positions, start=1):
                            xa = abs(position.x)
                            ya = abs(position.y)
                            if xa < beam_field_size_halfwidth and ya < beam_field_size_halfheight:
                                pass
                            elif xa <= beam_field_size_halfwidth_limit and ya <= beam_field_size_halfheight_limit:
                                spotlist.append((segment.NominalEnergy, j, position, "Caution"))
                            else:
                                spotlist.append((segment.NominalEnergy, j, position, "Undeliverable"))
                            if xa > worst_spot_value:
                                worst_spot_value = xa
                                worst_spot = (segment.NominalEnergy, position)
                            if ya > worst_spot_value:
                                worst_spot_value = ya
                                worst_spot = (segment.NominalEnergy, position)
                    
                    if not spotlist: 
                        beam_status = "Deliverable"
                        print(name, beam_status, worst_spot)
                        result += f"Beam [{name}]:\n - Status: {beam_status}\n - Worst spot: \n   - {round(worst_spot[0], 1)} MeV, x = {ceil(10*worst_spot[1].x)/10} cm, y = {ceil(10*worst_spot[1].y)/10} cm\n\n"
                        continue
                        
                    elif any(t[-1] == "Undeliverable" for t in spotlist): #Check if any were a 2
                        error_severity = 5
                        beam_status = "Undeliverable"
                    else:
                        error_severity = 4
                        beam_status = "Caution"
                    
                    result += f"Beam [{name}]:\n - Status: {beam_status}" + "\n".join(f"   - Spot: {round(e)} Mev, #{n}, x = {ceil(10*p.x)/10} cm, y = {ceil(10*p.y)/10} cm" for e, n, p, c in spotlist) +"\n\n"
                    
                if error_severity <= 2 :
                    comment = "All beam spot positions within tolerance!"
                elif error_severity <= 3:
                    comment = "One or more beams are borderline deliverable!"
                    short_comment = "Borderline positions"
                else:
                    comment = "One or more beams did not pass!"
                    short_comment = "Undeliverable"
                if result: result = result[:-2]
                new_status_frame(testname=testname, light=error_severity, result=result, reference=reference, comment=comment, short_comment=short_comment, test_description=test_description)
            except Exception as except_msg:
                raise_check_error(self, testname, except_msg)
        
        
        def d0(self, progressbar_step, progressbar_total): #Calculation label
            self.progressbar.update(steps=progressbar_total, step=progressbar_step)
            self.structure_checks_label = ttk.Label(self.content_frame.inner_frame, text="Dose calculation checks  ", style="Content.TLabel")
            self.structure_checks_label.pack(anchor="nw", fill="x", pady=(self.scale(5),self.scale(0)), padx=(self.scale(30),self.scale(5)))
        
        
        def d1(self, progressbar_step, progressbar_total): #Dose calculation grid
            testname = "d1. Dose grid"
            reference = "Ok: 1-2mm \nCaution: 3mm \nAll values equal"
            short_comment = ""
            test_description = (
                "This test checks that the dose grid has the expected resolution, depending on anatomical region, and that it is isotropic.")
            self.progressbar.update(steps=progressbar_total, step=progressbar_step)
            try:
                dosegridsize = self.selected_plan.BeamSets[0].FractionDose.InDoseGrid.VoxelSize
                dosegridsize = {keys: values * 10 for keys, values in dosegridsize.items()} #convert from cm to mm
                dosegridsize_x = dosegridsize["x"]
                dosegridsize_y = dosegridsize["y"]
                dosegridsize_z = dosegridsize["z"]
                list_of_results_errors = []
                list_of_results_errors.append(f"Dose grid: \n- x = {dosegridsize_x}mm\n- y = {dosegridsize_y}mm\n- z = {dosegridsize_z}mm")
                error_severity = 2 #Green
                if len(set(dosegridsize.values())) == 1 and (max(dosegridsize.values()) == 1 or max(dosegridsize.values()) == 2):
                    comment = "The dose grid size is normal!"
                    reference = ""
                elif len(set(dosegridsize.values())) == 1 and max(dosegridsize.values()) == 3:
                    comment = "The dose grid size is larger than normal!"
                    short_comment = "Grid = 3mm"
                    error_severity = 4 #Orange
                elif len(set(dosegridsize.values())) == 1 and max(dosegridsize.values()) >= 4:
                    comment = "The dose grid size is larger than acceptable!"
                    short_comment = f"Grid = {max(dosegridsize.values())}mm"
                    error_severity = 5 #Red
                else:
                    comment = "The dose grid size is not equal along xyz-axis or numbers are not rounded!"
                    short_comment = "Grid size uneven or unrounded"
                    error_severity = 4 #Orange
                result = ""
                result += "".join([f"{error}\n\n" for error in list_of_results_errors])
                result = result[:-2]
                new_status_frame(testname=testname, light=error_severity, result=result, reference=reference, comment=comment, short_comment=short_comment, test_description=test_description)
            except Exception as except_msg:
                raise_check_error(self, testname, except_msg)
        
        
        def d2(self, progressbar_step, progressbar_total): #Dose calculation settings
            testname = "d2. Calculaton settings"
            reference = "Iterations > 100 \nTolerance = 1e-08 \nLimits = 3-300"
            short_comment = ""
            test_description = ("This test checks that the optimization settings are set correctly.")
            self.progressbar.update(steps=progressbar_total, step=progressbar_step)
            try:
                list_of_results_errors = []
                if not self.selected_plan.PlanOptimizations[0].Objective == None:
                    error_severity = 2 #Green
                    ions_per_spot = self.selected_plan.PlanOptimizations[0].OptimizationParameters.DoseCalculation.OptimizationDoseAlgorithm.IonMCHistoriesPerSpotForOptimization
                    iterations = self.selected_plan.PlanOptimizations[0].OptimizationParameters.Algorithm.MaxNumberOfIterations
                    solutiontolerance = self.selected_plan.PlanOptimizations[0].OptimizationParameters.Algorithm.OptimalityTolerance
                    spotweightlimits = self.selected_plan.PlanOptimizations[0].OptimizationParameters.PencilBeamScanningProperties.SpotWeightLimits
                    spotweightlimitsmargin = self.selected_plan.PlanOptimizations[0].OptimizationParameters.PencilBeamScanningProperties.SpotWeightLimitsMargin
                    match self.selected_template:
                        case template if "Head and Neck" in template:
                            ions_per_spot_tolerance = 30000
                        case template if "Brain" in template:
                            ions_per_spot_tolerance = 10000
                        case template if "Lung" in template:
                            ions_per_spot_tolerance = 50000
                        case _:
                            ions_per_spot_tolerance = 10000
                    if ions_per_spot < ions_per_spot_tolerance:
                        list_of_results_errors.append(f"Ions/spot low: \n- Ions = {ions_per_spot} \n- Should be = {ions_per_spot_tolerance}")
                        error_severity = 3
                    else:
                        list_of_results_errors.append(f"Ions/spot: \n- Ions = {ions_per_spot}")
                    if 100 > iterations:
                        list_of_results_errors.append(f"Calculation iterations low: \n- Iterations = {iterations}")
                        error_severity = 3
                    else:
                        list_of_results_errors.append(f"Calculation iterations: \n- Iterations = {iterations}")
                    if not solutiontolerance == 1e-08:
                        list_of_results_errors.append(f"Optimal solution tolerance not standard: \n- Tolerance = {solutiontolerance}")
                        error_severity = 3
                    else:
                        list_of_results_errors.append(f"Optimal solution tolerance: \n- Tolerance = {solutiontolerance}")
                    if spotweightlimits["x"] != 3 or spotweightlimits["y"] != 300:
                        list_of_results_errors.append(f"Spot Weight Limits not standard: \n- Limits = {[spotweightlimits['x'], spotweightlimits['y']]}")
                        error_severity = 3
                    else:
                        list_of_results_errors.append(f"Spot Weight Limits: \n- Limits = {[spotweightlimits['x'], spotweightlimits['y']]}")
                    if not spotweightlimitsmargin == 0.05:
                        list_of_results_errors.append(f"Spot Weight Limits Margin not standard: \n- Margin = {spotweightlimitsmargin}")
                        error_severity = 3
                    else:
                        list_of_results_errors.append(f"Spot Weight Limits Margin: \n- Margin = {spotweightlimitsmargin}")
                else:
                    error_severity = 6
                    short_comment = "Imported plan?"
                    comment = "Plan has no optimization, it is imported?"
                    reference = ""
                
                result = ""
                if error_severity <= 2 :
                    comment = "Settings appear normal"
                    result += "".join([f"{error}\n\n" for error in list_of_results_errors])
                    result = result[:-2]
                    reference = ""
                elif error_severity < 6:
                    comment = "One or more settings are irregular!"
                    short_comment = "Irregular settings"
                    result += "".join([f"{error}\n\n" for error in list_of_results_errors])
                    result = result[:-2]
                new_status_frame(testname=testname, light=error_severity, result=result, reference=reference, comment=comment, short_comment=short_comment, test_description=test_description)
            except Exception as except_msg:
                raise_check_error(self, testname, except_msg)
        
        
        def d3(self, progressbar_step, progressbar_total): #Robustness in dose calculation settings
            testname = "d3. Robustness settings"
            short_comment, result = "", ""
            test_description = ("This test checks that the robust optimization settings are correct, based on anatomical region.")
            self.progressbar.update(steps=progressbar_total, step=progressbar_step)
            try:
                match self.selected_template:
                    case template if "Total CNS axis" in template:
                        DensityUncertainty = 3.5 # %
                        PositionUncertainty = 5 # mm
                        reference = "DensityUncertainty = 3.5% \nPositionUncertainty = 5mm"
                    case template if "Head and Neck" in template:
                        DensityUncertainty = 3.5 # %
                        PositionUncertainty = 4 # mm
                        reference = "DensityUncertainty = 3.5% \nPositionUncertainty = 4mm"
                    case template if "Brain" in template:
                        DensityUncertainty = 3.5 # %
                        PositionUncertainty = 3 # mm
                        reference = "DensityUncertainty = 3.5% \nPositionUncertainty = 3mm"
                    case _:
                        error_severity = 1
                        short_comment = "Template not selected"
                        comment = "Can not evaluate without template \n(or selected template is not supported)"
                        reference = ""
                        result = ""
                        frame = StatusCheck(self.content_frame.inner_frame, self.information_frame.inner_frame, self.scale, self.colors, testname=testname, light=error_severity, result=result, reference=reference, comment=comment, short_comment=short_comment)
                        frame.pack(anchor="n", fill="x", pady=self.scale(5), padx=self.scale(5))
                        return
                
                if not self.selected_plan.PlanOptimizations[0].Objective == None:
                    error_severity = 2 #Green
                    plan_DU = round(self.selected_plan.PlanOptimizations[0].OptimizationParameters.RobustnessParameters.DensityUncertaintyParameters.DensityUncertainty*100,1)
                    plan_PU_ant = [self.selected_plan.PlanOptimizations[0].OptimizationParameters.RobustnessParameters.PositionUncertaintyParameters.PositionUncertaintyAnterior, "Anterior"]
                    plan_PU_inf = [self.selected_plan.PlanOptimizations[0].OptimizationParameters.RobustnessParameters.PositionUncertaintyParameters.PositionUncertaintyInferior, "Inferior"]
                    plan_PU_lef = [self.selected_plan.PlanOptimizations[0].OptimizationParameters.RobustnessParameters.PositionUncertaintyParameters.PositionUncertaintyLeft, "Left"]
                    plan_PU_rig = [self.selected_plan.PlanOptimizations[0].OptimizationParameters.RobustnessParameters.PositionUncertaintyParameters.PositionUncertaintyRight, "Right"]
                    plan_PU_pos = [self.selected_plan.PlanOptimizations[0].OptimizationParameters.RobustnessParameters.PositionUncertaintyParameters.PositionUncertaintyPosterior, "Posterior"]
                    plan_PU_sup = [self.selected_plan.PlanOptimizations[0].OptimizationParameters.RobustnessParameters.PositionUncertaintyParameters.PositionUncertaintySuperior, "Superior"]
                    plan_PU_formation = self.selected_plan.PlanOptimizations[0].OptimizationParameters.RobustnessParameters.PositionUncertaintyParameters.PositionUncertaintyFormation
                    
                    plan_PU_values = [plan_PU_ant,plan_PU_inf,plan_PU_lef,plan_PU_rig,plan_PU_pos,plan_PU_sup]
                    incorrect_PU_values = [[round(value * 10, 2), name] for value, name in plan_PU_values if round(value * 10, 2) != PositionUncertainty]
                    PU_values_all_equal = len({item[0] for item in plan_PU_values}) == 1
                    
                    
                    if not plan_DU == DensityUncertainty:
                        error_severity = 3
                        result += f"- Density Uncertainty = {plan_DU}\n\n"
                    
                    if not plan_PU_formation in ["Automatic", "AxesAndDiagonalEndPoints"]:
                        error_severity = 3
                        result += f"- Density Uncertainty = {plan_DU}\n\n"
                    
                    if not (len(incorrect_PU_values) == 0 and PU_values_all_equal):
                        error_severity = 3
                        result += "".join([f"- {name} = {round(value,1)}mm\n\n" for value, name in incorrect_PU_values])
                        
                else:
                    error_severity = 6
                    short_comment = "Imported plan?"
                    comment = "Plan has no robust optimization, it is imported?"
                    reference = ""
                
                if error_severity <= 2 :
                    comment = "Robustness settings appear normal"
                    result += "".join([f"- {name} = {value*10}mm\n" for value, name in plan_PU_values])
                    result += f"\n- Formation = {plan_PU_formation}\n\n"
                    result += f"- Density Uncertainty = {plan_DU}%\n\n"
                    result = result[:-2]
                    reference = ""
                elif error_severity < 6:
                    comment = "One or more settings are irregular!"
                    short_comment = "Irregular settings"
                    result = result[:-2]
                    
                new_status_frame(testname=testname, light=error_severity, result=result, reference=reference, comment=comment, short_comment=short_comment, test_description=test_description)
            except Exception as except_msg:
                raise_check_error(self, testname, except_msg)
        
        
        def e0(self, progressbar_step, progressbar_total): #Evaluation label
            self.progressbar.update(steps=progressbar_total, step=progressbar_step)
            self.structure_checks_label = ttk.Label(self.content_frame.inner_frame, text="Evaluation checks  ", style="Content.TLabel")
            self.structure_checks_label.pack(anchor="nw", fill="x", pady=(self.scale(5),self.scale(0)), padx=(self.scale(30),self.scale(5)))
        
        
        def e1(self, progressbar_step, progressbar_total):
            testname = "e1. LET weighted dose"
            error_severity, short_comment, result, reference, comment = 3, "Missing LWD", f"No LET weighted dose evaluation was found for {[self.selected_plan.Name]}", "", "Missing LET weighted dose evaluation"
            test_description = ("This test checks that an LET weighted evaluation dose exists")
            self.progressbar.update(steps=progressbar_total, step=progressbar_step)
            try:
                if len(rs_case.TreatmentDelivery.FractionEvaluations) > 0:
                    for dose_exam in rs_case.TreatmentDelivery.FractionEvaluations[0].DoseOnExaminations:
                        for evaluation_dose in dose_exam.DoseEvaluations:
                            if hasattr(evaluation_dose, "CustomDoseProperties"):
                                if evaluation_dose.CustomDoseProperties is not None and evaluation_dose.CustomDoseProperties.Description == "LWD_c_0.055um/keV":
                                    if evaluation_dose.ForBeamSet.DicomPlanLabel == self.selected_plan.BeamSets[0].DicomPlanLabel:
                                        error_severity, short_comment, result, reference, comment = 2, "", "", "", "An LET weighted dose evaluation was found to be coupled with this plan"
                                        break
                elif self.selected_plan.PlanOptimizations[0].Objective == None:
                    error_severity, short_comment, result, reference, comment = 6, "Imported plan?", "", "", "Plan has no evaluations or objectives, it is imported?"
                new_status_frame(testname=testname, light=error_severity, result=result, reference=reference, comment=comment, short_comment=short_comment, test_description=test_description)
            except Exception as except_msg:
                raise_check_error(self, testname, except_msg)
        
        def i0(self, progressbar_step, progressbar_total): #Imaging label
            self.progressbar.update(steps=progressbar_total, step=progressbar_step)
            self.structure_checks_label = ttk.Label(self.content_frame.inner_frame, text="Imaging checks  ", style="Content.TLabel")
            self.structure_checks_label.pack(anchor="nw", fill="x", pady=(self.scale(5),self.scale(0)), padx=(self.scale(30),self.scale(5)))
        
        def i1(self, progressbar_step, progressbar_total): #Ct calibration curve
            testname = "i1. CT calibration curve"
            test_description = ("This test checks the selected CT imaging system (calibration curve) and the study description for patterns of adult/child protocols. "
                                "This is matched against the approximate age of the patient based on the patient ID and todays date.")
            imaging_system_calibration_curves = {"Adult":"HBEHUSAKMF03CT","Child":"HBEHUSAKMF03CT_barn"}
            self.progressbar.update(steps=progressbar_total, step=progressbar_step)
            try:
                imaging_system = self.examination.EquipmentInfo.ImagingSystemReference.ImagingSystemName
                try:
                    study_description = list(self.examination.GetStoredDicomTagValueForVerification(Group=0x0008, Element=0x1030).values())[0] #Study description
                except:
                    study_description = "*Anonymized/Missing*"
                    print("CT description missing")
                patient_ID = rs_patient.PatientID
                error_severity, short_comment, result, reference, comment = 6, "Patient ID invalid", f"The ID of the current patient was not valid. \n - ID: [{patient_ID}]", "", ""
                if bool(re.fullmatch(r'\d{11}', patient_ID)): #Check if ID is typical
                    assumed_age = (datetime.now() - datetime.strptime(patient_ID[:6], "%d%m%y")).days // 365
                    if assumed_age < 0: assumed_age += 100 #if age is negative due to year error.
                    if 0 <= assumed_age < 18 or "child" in study_description.lower() or "barn" in study_description.lower():
                        if imaging_system == imaging_system_calibration_curves["Child"]:
                            error_severity, short_comment, result, reference, comment = 2, "", f" - Calculated age: \n     {assumed_age}\n - Calibration curve: \n     {imaging_system}\n - Study description: \n     {study_description}", "", "Correct calibration curve for children."
                        else:
                            error_severity, short_comment, result, reference, comment = 3, "Calibration curve", f" - Calculated age: \n     {assumed_age}\n - Calibration curve: \n     {imaging_system}\n - Study description: \n     {study_description}", f"Calibration curve should be: \n - {imaging_system_calibration_curves['Child']}", "Patient is young or child protocol was used, yet calibration curve for adults is selected."
                    else:
                        if imaging_system == imaging_system_calibration_curves["Adult"]:
                            error_severity, short_comment, result, reference, comment = 2, "", f" - Calculated age: \n     {assumed_age}\n - Calibration curve: \n     {imaging_system}\n - Study description: \n     {study_description}", "", "Correct calibration curve for adults."
                        else:
                            error_severity, short_comment, result, reference, comment = 3, "Calibration curve", f" - Calculated age: \n     {assumed_age}\n - Calibration curve: \n     {imaging_system}\n - Study description: \n     {study_description}", f"Calibration curve should be: \n - {imaging_system_calibration_curves['Adult']}", "Patient is an adult, yet calibration curve for children is selected."
                new_status_frame(testname=testname, light=error_severity, result=result, reference=reference, comment=comment, short_comment=short_comment, test_description=test_description)
            except Exception as except_msg:
                raise_check_error(self, testname, except_msg)
        
        
        #Functions
        beam_functions = {name: val for name, val in locals().items() if callable(val) and name.startswith("b")}
        dose_functions = {name: val for name, val in locals().items() if callable(val) and name.startswith("d")}
        struct_functions = {name: val for name, val in locals().items() if callable(val) and name.startswith("s")}
        evaluation_functions = {name: val for name, val in locals().items() if callable(val) and name.startswith("e")}
        imaging_functions = {name: val for name, val in locals().items() if callable(val) and name.startswith("i")}
        combined_all_functions = {**dose_functions, **beam_functions, **struct_functions, **evaluation_functions, **imaging_functions}
        
        self.progressbar.set_status("Running")
        match checks:
            case "all":
                number_of_functions: int = len(combined_all_functions)
                self.progressbar.update(steps=number_of_functions, step=0)
                for i, (name, func) in enumerate(sorted(combined_all_functions.items()), start=1):
                    func(self, i, number_of_functions)
                
                
        #cleanup
        self.progressbar.set_status("Saving...")
        if self.isodose20: self.isodose20.OfRoi.DeleteRoi()
        rs_patient.Save()
        self.progressbar.clear()

#NOT IN USE - A Class for creating a table with editing options
class EditableTreeView():
    def __init__(self, data_frame: tk.Widget, extra_frame: tk.Widget, settings: Settings, colors: Color_scheme(), data, datatype: str = "beams"):
        self.data_frame = data_frame
        self.extra_frame = extra_frame
        self.settings = settings
        self.colors = colors
        self.datatype = datatype
        self.model = {}
        
        #Build tree
        self.cols = self.datatypeHeaders(datatype)
        self.tree = ttk.Treeview(self.data_frame, columns=self.cols, show="headings", selectmode="browse")
        for c in self.cols:
            self.tree.heading(c, text=c)
            self.tree.column(c, width=settings.scale(90), anchor="center")
        self.tree.pack(fill="both", expand=True, padx=6, pady=6)
        
        #Scrollbar
        self.scrollbar = ttk.Scrollbar(data_frame, orient="vertical", command=self.tree.yview)
        self.scrollbar.pack(side="right", fill="y")
        self.tree.configure(yscrollcommand=self.scrollbar.set)
        
        #On selection
        self.tree.bind("<<TreeviewSelect>>", lambda e: self._on_select())
        
        #Data
        self.populate(data, datatype)
        self._edit_widgets = {}
        
        #Set headers of table
        def datatypeHeaders(self, datatype: str) -> List(str):
            match datatype:
                case "beams":
                    return ["Gantry", "Couch", "RS", "Active"]
                case "dose":
                    return ["Target", "Dose", "Fracitons", "Active"]
        
        def populate(self, data, datatype: str):
            if datatype:
                self.datatype = datatype
                #self.cols = self.datatypeHeaders(datatype) or self.cols
            #clear tree and model
            for iid in self.tree.get_children():
                self.tree.delete(iid)
            self.model.clear()
            
            #normalize rows into dicts
            self.rows = [dict(x) for x in data]
            
            for i, row in enumerate(self.rows):
                self.tree.insert("", "end", iid=f"r{i}", values=row)

#Used by clinical goals for splitting units from values
def _parse_value_unit(value: str | int | float,*,default_unit: str) -> tuple[float, str]:
    #Parse a numeric or string value and apply implied units if missing
    if isinstance(value, (int, float)):
        return float(value), default_unit
    value = value.strip()
    if value.endswith("%"):
        return float(value[:-1]), "%"
    if value.endswith("cc"):
        return float(value[:-2]), "cc"
    if value.endswith("Gy"):
        return float(value[:-2]), "Gy"
    # Implied unit
    return float(value), default_unit

@dataclass
class _StructureSpec: 
    #Used for template planning
    name: str
    color: str
    type: str
    operator: Callable | None = None
    operator_label: str | None = None
    should_create_override: bool = False   #if true, then 'should_create' is always false, and must be activated by user manually
    should_create_reasoning: list[str] = field(default_factory=lambda: ["0", "0", "0"])  #explains the reason for disabling, missing/contoured/override
    should_create: bool = False         #if true, then structure should be created if conditions apply

@dataclass
class _DoseComponent:
    #Represents the dose-related part of a clinical goal.
    values_original: List[float]
    unit: Literal["Gy", "%"]
    values_resolved: Optional[List[float]] = None
    eqd2_enabled: bool = False
    eqd2_applied: bool = False
    def __post_init__(self) -> None:
        if self.values_resolved is None:
            self.values_resolved = list(self.values_original)
    def _resolve(self, old_tol: float | None = None, old_fx: int | None = None, new_fx: int | None = None, ab: float | None = None) -> None:
        if not self.eqd2_enabled:
            self.values_resolved = self.values_original
            self.eqd2_applied = False
            return
        if self.unit != "Gy":
            self.values_resolved = self.values_original
            self.eqd2_applied = False
            return
        resolved = []
        for v in self.values_original:
            new_tol = self._convert_fractionation(old_tol=v, old_fx=old_fx, new_fx=new_fx, ab=ab)
            resolved.append(new_tol)
        self.values_resolved = resolved
        self.eqd2_applied = True
    def _convert_fractionation(self, old_tol, old_fx, new_fx, ab):
        """
        Convert total physical dose delivered in old_fx fractions
        to biologically equivalent total physical dose delivered in new_fx fractions.
        """
        # Biological effect constant
        K = old_tol * (1 + old_tol / (old_fx * ab))
    
        b = new_fx * ab
        c = -K * new_fx * ab
    
        # Quadratic solution (a = 1)
        new_tol = (-b + sqrt(b*b - 4*c)) / 2
        return new_tol

@dataclass
class _VolumeComponent:
    #Represents the volume-related part of a clinical goal.
    values: List[float]
    unit: Literal["%", "cc", "Dmean", "Dmax", "Dmin"]

@dataclass
class _ResolvedClinicalGoal:
    #Backend representation of a clinical goal.
    cg_id: str
    roi_intended: str
    goal_index: int
    cg_definition: Dict[str, Any]
    roi_match: Optional[str] = None
    comment: Optional[str] = None
    enabled: bool = False
    alphabeta: float = 3.0
    dose_reference: float | None = None #for targets
    AtLeast: bool = False
    #Constraint
    constraint_axis: Literal["Dose", "Volume"] = "Dose"
    dose_component: Optional[_DoseComponent] = None
    volume_component: Optional[_VolumeComponent] = None
    #Applicability
    template_applicable: bool = False
    fractionation_applicable: bool = False
    eqd2_required: bool = False
    fully_applicable: bool = False
    inapplicable_reasons: List[str] = field(default_factory=list)

#This class is used by the planning class for clinical goals evaluation
class _ClinicalGoalBackend:
    def __init__(self) -> None:
        self.clinical_goals: List[_ResolvedClinicalGoal] = []
        self.unmatched_rois: list[str] = []
        self.unmatched_cgs: list[_ResolvedClinicalGoal] = []
    def build_from_library(self, cg_oars: Dict[str, Dict[str, Any]], cg_targets: Dict[str, Dict[str, Any]], abbreviations: Dict[str, str], existing_structures: List[str], prescription_dose: float, prescription_fx: int) -> None:
        self.clinical_goals.clear()
        self.abbreviations = abbreviations
        cg_counter = 0
        #Oar processing
        for roi_name, roi_data in cg_oars.items():
            goals = roi_data.get("goals", [])
            for goal_index, goal_def in enumerate(goals):
                cg_id = f"CG_{cg_counter:05d}"
                cg_counter += 1
                resolved = _ResolvedClinicalGoal(cg_id=cg_id, roi_intended=roi_name, goal_index=goal_index, cg_definition=goal_def, alphabeta=roi_data.get("ab", 3))
                self.clinical_goals.append(resolved)
        #GTVs if any
        gtv_structs = self._match_structures_by_prefix(existing_structures, "GTV")
        for roi_name in gtv_structs:
            roi_data = cg_targets.get("GTV", {})
            goals = roi_data.get("goals", [])
            for goal_index, goal_def in enumerate(goals):
                cg_id = f"CG_{cg_counter:05d}"
                cg_counter += 1
                compare_atleast = True if not goal_def.get("compare", "") == "AtMost" else False
                resolved = _ResolvedClinicalGoal(cg_id=cg_id, roi_intended=roi_name, goal_index=goal_index, cg_definition=goal_def, alphabeta=roi_data.get("ab", 10), AtLeast=compare_atleast)
                self.clinical_goals.append(resolved)
        #CTVs
        ctv_structs = self._match_structures_by_prefix(existing_structures, "CTV")
        ctv_structs = [x for x in ctv_structs if x != "CTVu"] #Remove CTVu
        ctv_data = [(roi_name, self._get_ctv_effective_dose(roi_name, prescription_dose, prescription_fx)) for roi_name in ctv_structs]
        ctvs_sorted = sorted(ctv_data, key=lambda x: x[1], reverse=True)
        if ctvs_sorted:
            highest = ctvs_sorted[0]
            others = ctvs_sorted[1:]
        else:
            highest = None
            others = []
        if highest:
            roi_name, effective_dose = highest
            roi_data = deepcopy(cg_targets.get("SCRIPT_CTV_HIGHEST", {}))
            print(roi_data)
            goals = roi_data.get("goals", [])
            for goal_index, goal_def in enumerate(goals):
                cg_id = f"CG_{cg_counter:05d}"
                cg_counter += 1
                compare_atleast = True if not goal_def.get("compare", "") == "AtMost" else False
                resolved = _ResolvedClinicalGoal(cg_id=cg_id, roi_intended=roi_name, goal_index=goal_index, cg_definition=goal_def, alphabeta=roi_data.get("ab", 10), dose_reference=effective_dose, AtLeast=compare_atleast)
                self.clinical_goals.append(resolved)
        for roi_name, effective_dose in others:
            roi_data = deepcopy(cg_targets.get("SCRIPT_CTV_NOT_HIGHEST", {}))
            print(roi_data)
            goals = roi_data.get("goals", [])
            for goal_index, goal_def in enumerate(goals):
                cg_id = f"CG_{cg_counter:05d}"
                cg_counter += 1
                compare_atleast = True if not goal_def.get("compare", "") == "AtMost" else False
                resolved = _ResolvedClinicalGoal(cg_id=cg_id, roi_intended=roi_name, goal_index=goal_index, cg_definition=goal_def, alphabeta=roi_data.get("ab", 10), dose_reference=effective_dose, AtLeast=compare_atleast)
                self.clinical_goals.append(resolved)
        #Targets otherwise
        for roi_name, roi_data in cg_targets.items():
            goals = roi_data.get("goals", [])
            for goal_index, goal_def in enumerate(goals):
                cg_id = f"CG_{cg_counter:05d}"
                cg_counter += 1
                compare_atleast = True if not goal_def.get("compare", "") == "AtMost" else False
                resolved = _ResolvedClinicalGoal(cg_id=cg_id, roi_intended=roi_name, goal_index=goal_index, cg_definition=goal_def, alphabeta=roi_data.get("ab", 10), AtLeast=compare_atleast)
                self.clinical_goals.append(resolved)
        
    #Used for matching doses for clinical goal targets
    def _get_ctv_effective_dose(self, name: str, prescription_dose: float, prescription_fx: int | None = None):
        extracted = self._extract_ctv_dose(name, prescription_fx)
        return extracted if extracted is not None else prescription_dose
    def _extract_ctv_dose(self, name: str, prescription_fx: int | None = None):
        match = re.search(r"CTV.*?(\d+(\.\d+)?)", name)
        if not match:
            return None
        nominal_dose = float(match.group(1))
        # Apply fractionation correction if fx is provided
        if prescription_fx and prescription_fx > 0:
            dose_per_fx = round(nominal_dose / prescription_fx, 2)
            corrected_dose = dose_per_fx * prescription_fx
            return corrected_dose
        return nominal_dose
    
    #Used for matching target structures
    def _match_structures_by_prefix(self, structures, prefix):
        return [s for s in structures if s.startswith(prefix)]
    
    #def get_all(self) -> List[_ResolvedClinicalGoal]:
    #    return list(self.clinical_goals)
    def reconcile_rois(self, roi_names: list[str]) -> None:
        #Match intended ROIs from CG library to actual ROIs in TPS.
        tps_rois = set(roi_names)
        
        #Track which TPS ROIs are matched by at least one CG
        matched_tps_rois: set[str] = set()
        
        self.unmatched_cgs.clear()
        for cg in self.clinical_goals:
            intended = cg.roi_intended
            
            if intended in tps_rois:
                cg.roi_match = intended
                matched_tps_rois.add(intended)
            else:
                cg.roi_match = None
                cg.comment = ""
                self.unmatched_cgs.append(cg)
        #ROIs that exist in TPS but have no CGs
        self.unmatched_rois = sorted(tps_rois - matched_tps_rois)
    #Process each clinical goal into components
    def parse_constraints(self) -> None:
        for cg in self.clinical_goals:
            goal_type = cg.cg_definition.get("type")
            tolerance = cg.cg_definition.get("tolerance")
            secondary = cg.cg_definition.get("secondary")
            
            if not goal_type or tolerance is None:
                cg.inapplicable_reasons.append("Missing type or tolerance")
                continue
            goal_type = goal_type.strip()
            
            #Dose-at-volume goals
            if goal_type.startswith("D"):
                cg.constraint_axis = "Dose"
                #Parse volume from type
                if goal_type in ("Dmean", "Dmax", "Dmin"):
                    cg.volume_component = _VolumeComponent(values=[None],unit=goal_type) #values=[None] indicates implicit whole-ROI (mean/max/min dose)
                else:
                    vol_str = goal_type[1:]
                    if vol_str.endswith("%"):
                        vol_value = float(vol_str[:-1])
                        vol_unit = "%"
                    elif vol_str.endswith("cc"):
                        vol_value = float(vol_str[:-2])
                        vol_unit = "cc"
                    else:
                        try:
                            vol_value = float(vol_str)
                        except ValueError:
                            cg.inapplicable_reasons.append(f"Unrecognized D-type: {goal_type}")
                            continue
                        vol_unit = "cc"   # implied
                    cg.volume_component = _VolumeComponent(values=[vol_value],unit=vol_unit)
                #Parse dose tolerances
                dose_values: list[float] = []
                val, unit = _parse_value_unit(tolerance, default_unit="Gy")
                dose_unit = unit
                dose_values.append(val)
                if secondary is not None:
                    val2, unit2 = _parse_value_unit(secondary, default_unit=dose_unit)
                    dose_values.append(val2)
                cg.dose_component = _DoseComponent(values_original=dose_values, unit=dose_unit)
                if cg.dose_component.unit == "%" and cg.dose_reference is not None:
                    absolute_values = [round(v * cg.dose_reference/100,2) for v in cg.dose_component.values_original]
                    cg.dose_component.values_original = absolute_values
                    cg.dose_component.values_resolved = list(absolute_values)
                    cg.dose_component.unit = "Gy"
                    cg.cg_definition["tolerance"] = absolute_values[0]
                    if "secondary" in cg.cg_definition: cg.cg_definition["secondary"] = absolute_values[1]
                    
            # Volume-at-dose goals
            elif goal_type.startswith("V"):
                cg.constraint_axis = "Volume"
                #Parse dose from type
                dose_str = goal_type[1:]
                if dose_str.endswith("%"):
                    dose_value = float(dose_str[:-1])
                    dose_unit = "%"
                elif dose_str.endswith("Gy"):
                    dose_value = float(dose_str[:-2])
                    dose_unit = "Gy"
                else:
                    dose_value = float(dose_str)
                    dose_unit = "Gy"  # implied
                cg.dose_component = _DoseComponent(values_original=[dose_value], unit=dose_unit)
                if cg.dose_component.unit == "%" and cg.dose_reference is not None:
                    absolute_values = [round(v * cg.dose_reference/100,2) for v in cg.dose_component.values_original]
                    cg.dose_component.values_original = absolute_values
                    cg.dose_component.values_resolved = list(absolute_values)
                    cg.dose_component.unit = "Gy"
                    cg.cg_definition["type"] = cg.cg_definition["type"][:1] + str(absolute_values[0])
                
                #Parse volume tolerances
                vol_values: list[float] = []
                val, unit = _parse_value_unit(tolerance, default_unit="cc")
                vol_unit = unit
                vol_values.append(val)
                if secondary is not None:
                    val2, unit2 = _parse_value_unit(secondary, default_unit=vol_unit)
                    vol_values.append(val2)
                cg.volume_component = _VolumeComponent(values=vol_values,unit=vol_unit)
                
            # Unsupported
            else:
                cg.inapplicable_reasons.append(f"Unsupported goal type: {goal_type}")
    #Check if clinical goal should be enabled, and which reasons not to
    def apply_applicability(self, roi_names: list[str], n_fractions: int, selected_template: str, abbreviations: dict[str, str]):
        for cg in self.clinical_goals:
            #Check template
            if cg.cg_definition.get("template"):
                if not self._template_matches(cg.cg_definition["template"], selected_template, abbreviations):
                    cg.applicable = False
                    cg.inapplicable_reasons.append("Template mismatch")
            #Check fractionation
            valid_fx = cg.cg_definition.get("validfx")
            if valid_fx:
                valid_fx = self._expand_range(valid_fx) #Expand list of applicable fractionations
                if n_fractions not in valid_fx:
                    cg.applicable = False
                    cg.inapplicable_reasons.append(f"Invalid fractionation ({n_fractions} fx)")
                    cg.eqd2_required = True
            #Chech roi matching
            roi_lookup = {r.lower(): r for r in roi_names}
            roi_key = cg.roi_intended.lower()
            if roi_key in roi_lookup:
                cg.roi_match = roi_lookup[roi_key]
            else:
                cg.roi_match = None
                cg.inapplicable_reasons.append("ROI not found")
            #Summary
            cg.applicable = len(cg.inapplicable_reasons) == 0
            cg.enabled = cg.applicable
    #Matches template between clinical goal library and selected template
    def _template_matches(self, cg_templates: list[str], selected_template: str, abbreviations: dict[str, str]) -> bool:
        selected_lower = selected_template.lower()
        for key in cg_templates:
            expanded = abbreviations.get(key, key)
            if expanded.lower() in selected_lower:
                return True
        return False
    #Helperfunction to check fractionation pattern
    def _expand_range(self, nums: list[int]) -> list[int]: 
        if len(nums) == 1: 
            return nums[:] # return a copy unchanged 
        start, end = sorted(nums[:2]) 
        return list(range(start, end + 1))
    #Convert relative doses to absolute dose if applicable
    def _convert_dose(self, dose: int | float, prescription_dose: int | float):
        return dose*prescription_dose/10000
    #Helperfunction that process filter selection
    def _filter_cg(self,cg,filter_mode: str,selected_template: str) -> bool:
        if filter_mode == "show_all":
            return True
        if filter_mode == "applicable_only":
            return cg.applicable
        if filter_mode == "enabled_only":
            return cg.enabled
        if filter_mode == "template_only":
            return self._template_matches(cg.cg_definition.get("template", []),selected_template,self.abbreviations)
        if filter_mode == "disabled_in_template":
            return (not cg.enabled and self._template_matches(cg.cg_definition.get("template", []), selected_template, self.abbreviations))
        if filter_mode == "matched_rois_only":
            return cg.roi_match is not None
        return True
    #Helperfunction that process sorting selection
    def _sort_cg(self, cg, sort_mode: str):
        if sort_mode == "roi":
            return (cg.roi_intended.lower(),)
        if sort_mode == "type":
            return (cg.cg_definition["type"],)
        if sort_mode == "priority":
            return (cg.cg_definition["priority"], cg.roi_intended.lower())
        if sort_mode == "enabled_first":
            return (not cg.enabled, cg.roi_intended.lower())
        if sort_mode == "unmatched_first":
            return (cg.roi_match is not None, cg.roi_intended.lower())
        return (cg.roi_intended.lower(),)
    def get_projection(self, filter_mode: str, sort_mode: str, selected_template: str) -> list:
        projection = [cg for cg in self.clinical_goals if self._filter_cg(cg, filter_mode, selected_template)]
        projection.sort(key=lambda cg: self._sort_cg(cg, sort_mode))
        return projection
    #Helperfunction that process the clinical goal components into a single string
    def _format_constraint(self, cg) -> str:
        print(cg)
        goal_type = cg.cg_definition["type"]
        compare_sign = "<" if not cg.AtLeast else ">"
        if cg.constraint_axis == "Dose":
            values = cg.dose_component.values_original
            unit1 = cg.volume_component.unit if not cg.volume_component.unit.startswith("D") else ""
            if goal_type.endswith(unit1): unit1 = "" #Avoid double posting
            unit2 = cg.dose_component.unit if not cg.dose_component.unit.startswith("D") else ""
            s = f"{goal_type}{unit1} {compare_sign} {values[0]}{unit2}"
            if len(values) > 1:
                s += f" ({values[1]})"
            return s
        
        if cg.constraint_axis == "Volume":
            values = cg.volume_component.values
            unit1 = cg.dose_component.unit
            if goal_type.endswith(unit1): unit1 = "" #Avoid double posting
            unit2 = cg.volume_component.unit
            s = f"{goal_type}{unit1} {compare_sign} {values[0]}{unit2}"
            if len(values) > 1:
                s += f" ({values[1]})"
            return s
        return goal_type
    def activate_eqd2_for_required(self, new_fx, old_fx: int | None = None):
        for goal in self.clinical_goals:
            if getattr(goal, "eqd2_required", False): #If eqd2_flagg is true, calculate
                old_fractionation = old_fx if old_fx is not None else goal.cg_definition.get("defaultfx")
                goal.eqd2_enabled = True
                goal.dose_component._resolve(old_fx=old_fractionation, new_fx=new_fx, ab=goal.alphabeta)
    def deactivate_eqd2_all(self):
        for goal in self.clinical_goals:
            goal.eqd2_enabled = False
            goal.dose_component._resolve()

class planning():
    """
    This class is used for treatment planning (template based or automatic).
    1. Template based, consists of submodules, e.g. plan/structs/beams/optimization/evaluation.
    2. Automatic, currently unavailable.
    """
    def __init__(self, progressbar: StepProgressBar, root: tk.Tk):
        self.progressbar = progressbar
        self.root = root
        self.study_parameters = study_protocols()
        
        #This function resolves references in the 'template_beams_figure' dict
        def resolve_template_references(templates: dict) -> dict:
            resolved = {}
            for template_name, data in templates.items():
                resolved[template_name] = {}
                for key, value in data.items():
                    # If value is string → reference
                    if isinstance(value, str):
                        ref_value = templates[value].get(key)
                        resolved[template_name][key] = deepcopy(ref_value)
                    else:
                        resolved[template_name][key] = deepcopy(value)
            return resolved
        
        #Templates available. That are split into different categories as seen below. The submodules of the planning class uses different template-dics.
        self.templates: list[str] = [
            "CNS - Cerebral",
            "CNS - Cerebral Central",
            "Esophagus - PROTECT study",
            "Head & Neck - Bilateral", 
            "Head & Neck - Nasopharynx",
            "Head & Neck - Unilateral Left", 
            "Head & Neck - Unilateral Right",
            "Head & Neck - Bilateral 9 beams",
            "Thorax - ENLUCA study - Boost",
            ]
        self.template_beams: dict[str, list[str]] = {
            "CNS - Cerebral Central":
                ["CCW","*G270 C000", "*G290 C000", "*G250 C000", "*G90 C000", "*G70 C000", "*G110 C000", "*G90 C350", "*G270 C010"],
            "CNS - Cerebral":
                ["CCW","*G180 C000 R3 A10", "*G150 C000 R3 A10", "*G120 C000 R3 A10", "*G90 C000 R3 A10", "*G60 C000 R3 A10", "*G30 C000 R3 A10", 
                 "*G0 C000 R3 A10", "*G330 C000 R3 A10", "*G300 C000 R3 A10", "*G270 C000 R3 A10", "*G240 C000 R3 A10", "*G210 C000 R3 A10", "*G180.1 C000 R3 A10"],
            "Esophagus - PROTECT":
                ["CCW","*G180 C000", "G160 C000", "*G150 C000", "*G30 C000", "*G20 C000", "*G0 C000", "*340 C000", "*G350 C000", "*G210 C000", "G200 C000"],
            "Head & Neck - Bilateral":
                ["CCW","G210 C000 R3 A5","G310 C000 R3 A5","G0 C000 R3 A5","G50 C000 R3 A5","G150 C000 R3 A5","G180 C000 R3 A5","*G180.1 C000 R3 A5","*G270 C000 R3 A5","*G90 C000 R3 A5"],
            
            "Head & Neck - Bilateral 9 beams":
                ["CCW","G180 C000","G200 C000","G220 C000","G300 C000","G340 C000","G20 C000","G60 C000","G140 C000","G160 C000"],
            
            "Head & Neck - Nasopharynx":
                ["CCW","*G0 C000 R3 A5","G305 C000 R3 A5","G265 C000 R3 A5","G95 C000 R3 A5","G55 C000 R3 A5","*G270 C000 R3 A5",
                 "*G90 C000 R3 A5","*G310 C000 R3 A5","*G50 C000 R3 A5","*G210 C000 R3 A5","*G150 C000 R3 A5","*G180 C000 R3 A5","*G180.1 C000 R3 A5"],
            "Head & Neck - Unilateral Left":
                ["CCW","G0 C000 R3 A5","G50 C000 R3 A5","G150 C000 R3 A5","G180 C000 R3 A5","*G90 C000 R3 A5"],
            "Head & Neck - Unilateral Right":
                ["CW","G210 C000 R3 A5","G310 C000 R3 A5","G0 C000 R3 A5","G180.1 C000 R3 A5","*G270 C000 R3 A5"],
            "Thorax - ENLUCA study - Boost":
                ["CCW","*G180 C000", "*G150 C000", "*G120 C000", "*G90 C000", "*G60 C000", "*G30 C000", 
                 "*G0 C000", "*G330 C000", "*G300 C000", "*G270 C000", "*G240 C000", "*G210 C000", "*G180.1 C000"],
            }
        self.template_beams_avoid: dict[str, dict[str, list[float]]] = {
            "Head & Neck":{"zAvoid_Chin":[0], #Standard HN
                           "zAvoid_Shoulder":[90,150,210,270], #Standard HN
                           "zAvoid_Cranial":[50,55,150,180,180.1,210,305,310]} #Nasopharyngeal cancer
            }
        self.template_beams_figure: dict[str, dict[str, list[int | float | str]]] = {
            "Head & Neck - Bilateral":{
                "bodys1":[[0,0,200,260],[0,-50,300,150]], "targets1":[[0,15,10,10,"black"],[0,15,130,40],[-60,0,30,80],[60,0,30,80]], "others1":[[0,-55,40,50,"white"],[0,-55,20,25,"gray"]],
                "bodys2":[[0,0,300,300],[-40,-200,160,400]], "targets2":[[15,-100,10,10,"black"],[30,-50,80,40],[0,-150,50,210]], 
                "others2":[[-60,-200,40,400,"white"],[-30,40,200,140,"white"],[-60,-200,20,400,"gray"],[-30,40,180,120,"gray"],[90,40,50,50,"white"],[90,40,30,30,"dark blue"],[70,-60,120,60,"gray"]],
                "bodys3":[[0,0,200,300],[0,-200,380,300]], "targets3":[[0,-100,10,10,"black"],[0,-50,130,40],[50,-150,30,210],[-50,-150,30,210]], "others3":[[0,-200,20,400,"gray"],[0,-50,100,80,"gray"]],
                },
            "Head & Neck - Unilateral Left":{
                "bodys1":"Head & Neck - Bilateral", "targets1":[[40,15,10,10,"black"],[30,15,65,40],[60,0,30,80]], "others1":"Head & Neck - Bilateral",
                "bodys2":"Head & Neck - Bilateral", "targets2":"Head & Neck - Bilateral", "others2":"Head & Neck - Bilateral",
                "bodys3":"Head & Neck - Bilateral", "targets3":[[40,-100,10,10,"black"],[30,-50,65,40],[50,-150,30,210]], "others3":"Head & Neck - Bilateral",
                },
            "Head & Neck - Unilateral Right":{
                "bodys1":"Head & Neck - Bilateral", "targets1":[[-40,15,10,10,"black"],[-30,15,65,40],[-60,0,30,80]], "others1":"Head & Neck - Bilateral",
                "bodys2":"Head & Neck - Bilateral", "targets2":"Head & Neck - Bilateral", "others2":"Head & Neck - Bilateral",
                "bodys3":"Head & Neck - Bilateral", "targets3":[[-40,-100,10,10,"black"],[-30,-50,65,40],[-50,-150,30,210]], "others3":"Head & Neck - Bilateral",
                },
            "CNS - Cerebral":{
                "bodys1":[[0,0,200,260]], "targets1":[[0,-20,10,10,"black"],[0,-20,160,180]], "others1":[[0,-20,180,200,"white"],[40,90,40,40,"white"],[-40,90,40,40,"white"],[0,-20,170,190,"gray"],[-40,90,30,30,"dark blue"],[40,90,30,30,"dark blue"]],
                "bodys2":"Head & Neck - Bilateral", "targets2":[[-30,40,10,10,"black"],[-30,40,170,110]], "others2":"Head & Neck - Bilateral",
                "bodys3":"Head & Neck - Bilateral", "targets3":[[0,40,10,10,"black"],[0,40,130,110]], "others3":[[0,-200,40,600,"white"],[0,40,150,130,"white"],[0,-200,20,600,"gray"],[0,40,140,120,"gray"]],
                },
            "CNS - Cerebral Central":{
                "bodys1":"CNS - Cerebral", "targets1":[[0,-20,10,10,"black"],[0,-20,80,90]], "others1":"CNS - Cerebral",
                "bodys2":"Head & Neck - Bilateral", "targets2":[[-30,40,10,10,"black"],[-30,40,85,55]], "others2":"Head & Neck - Bilateral",
                "bodys3":"Head & Neck - Bilateral", "targets3":[[0,40,10,10,"black"],[0,40,65,55]], "others3":"CNS - Cerebral",
                },
            "Head & Neck - Nasopharynx":{
                "bodys1":"CNS - Cerebral", "targets1":[[0,40,10,10,"black"],[0,40,40,90]], "others1":"CNS - Cerebral",
                "bodys2":"Head & Neck - Bilateral", "targets2":[[15,-100,10,10,"black"],[30,-50,80,40],[0,-150,50,210]], "others2":"Head & Neck - Bilateral",
                "bodys3":"Head & Neck - Bilateral", "targets3":[[0,40,10,10,"black"],[0,40,30,40]], "others3":[[0,-200,20,400,"gray"],[0,-50,100,80,"gray"],[40,50,40,40,"white"],[-40,50,40,40,"white"],[-40,50,30,30,"dark blue"],[40,50,30,30,"dark blue"]],
                },
            "Thorax - Lung Left":{
                "bodys1":[[0,-20,400,300]], "targets1":[[70,-20,10,10,"black"],[70,-20,40,40]], "others1":[[60,-20,160,200,"gray"],[-60,-20,160,200,"gray"],[10,30,80,100,"lightgray"],[0,-20,20,290,"lightgray"],[0,-80,40,50,"white"],[0,-80,20,25,"gray"]],
                "bodys2":[[-20,-200,300,800],[0,250,300,300]], "targets2":[[-20,-20,10,10,"black"],[-20,-20,40,60]], "others2":[[-20,-150,200,500,"gray"],[-20,-200,300,100,"lightgray"]],
                "bodys3":[[0,-200,400,800],[0,250,200,300]], "targets3":[[70,-20,10,10,"black"],[70,-20,40,40]], "others3":[[60,-150,160,500,"gray"],[-60,-150,160,500,"gray"],[0,-200,400,100,"lightgray"],[10,-80,80,120,"lightgray"],[0,-200,20,800,"lightgray"]],
                },
            "Thorax - Lung Right":{
                "bodys1":"Thorax - Lung Left", "targets1":[[-70,-20,10,10,"black"],[-70,-20,40,40]], "others1":"Thorax - Lung Left",
                "bodys2":"Thorax - Lung Left", "targets2":"Thorax - Lung Left", "others2":"Thorax - Lung Left",
                "bodys3":"Thorax - Lung Left", "targets3":[[-70,-20,10,10,"black"],[-70,-20,40,40]], "others3":"Thorax - Lung Left",
                },
            "Thorax - ENLUCA study - Boost":{
                "bodys1":"Thorax - Lung Left", "targets1":"Thorax - Lung Left", "others1":"Thorax - Lung Left",
                "bodys2":"Thorax - Lung Left", "targets2":"Thorax - Lung Left", "others2":"Thorax - Lung Left",
                "bodys3":"Thorax - Lung Left", "targets3":"Thorax - Lung Left", "others3":"Thorax - Lung Left",
                },
            "Head & Neck - Bilateral 9 beams":{
                "bodys1":"Head & Neck - Bilateral", "targets1":"Head & Neck - Bilateral", "others1":"Head & Neck - Bilateral",
                "bodys2":"Head & Neck - Bilateral", "targets2":"Head & Neck - Bilateral", "others2":"Head & Neck - Bilateral",
                "bodys3":"Head & Neck - Bilateral", "targets3":"Head & Neck - Bilateral", "others3":"Head & Neck - Bilateral",
                },
            }
        self.template_beams_figure = resolve_template_references(self.template_beams_figure) #resolve references
        self.template_names: dict[str, str] = {
            "CNS - Cerebral":"01 P9IM cns",
            "CNS - Cerebral Central":"01 P9IM cns",
            "Esophagus - PROTECT study":"01 P9IM øso",
            "Head & Neck - Bilateral":"01 P9IM ønh",
            "Head & Neck - Nasopharynx":"01 P9IM ønh",
            "Head & Neck - Unilateral Left":"01 P9IM ønh",
            "Head & Neck - Unilateral Right":"01 P9IM ønh",
            "Head & Neck - Bilateral 9 beams":"01 P9IM ønh",
            "Thorax - ENLUCA study":"01 P9IM lung",
            }
        self.template_rois: dict[str, list[str]] = {
            "CNS - Cerebral":["BODY", "zArtefact", "zImplant", "zCranioFix"],
            "CNS - Cerebral Central":["BODY", "zArtefact", "zImplant", "zCranioFix"],
            "Esophagus - PROTECT study":["BODY", "ICTVp-IGTVp", "ICTV_expanded", "Lungs", "Lungs-IGTV", "SpinalCanal_PRV", "zArtefact", "zImplant", "zPacemaker"],
            "Head & Neck - Bilateral":["BODY", "zzBOX", "CTVu","zCTV_Left","zCTV_Right","zCTV_Post","zAvoid_Chin","zAvoid_Shoulder","zAvoid_Teeth","zArtefact","PCM_Sup","PCM_Mid","PCM_Inf","Submandibular_Total"],
            "Head & Neck - Bilateral 9 beams":["BODY", "zzBOX", "CTVu","zAvoid_Shoulder","zAvoid_Teeth","PCM_Sup","PCM_Mid","PCM_Inf","Submandibular_Total", "zRing_"],
            "Head & Neck - Nasopharynx":["BODY", "zzBOX", "CTVu","zCTV_Left","zCTV_Right", "zCTV_Cranial","zCTV_Post","zAvoid_Chin","zAvoid_Shoulder", "zAvoid_Cranial","zAvoid_Teeth","zArtefact","PCM_Sup","PCM_Mid","PCM_Inf","Submandibular_Total"],
            "Head & Neck - Unilateral Left":["BODY", "zzBOX", "CTVu","zCTV_Post","zAvoid_Chin","zAvoid_Shoulder","zAvoid_Teeth","zArtefact","PCM_Sup","PCM_Mid","PCM_Inf","Submandibular_Total"],
            "Head & Neck - Unilateral Right":["BODY", "zzBOX", "CTVu","zCTV_Post","zAvoid_Chin","zAvoid_Shoulder","zAvoid_Teeth","zArtefact","PCM_Sup","PCM_Mid","PCM_Inf","Submandibular_Total"],
            "Thorax - ENLUCA study":["BODY", "CTV-IGTVp", "zRing", "IGTVu", "Lungs", "Lungs-IGTV", "Skin", "zImplant", "zPacemaker"],
            }
        self.template_target_templates: dict[str, list[str]] = {
            "CNS":["SCRIPT_CTV", "SCRIPT_PTV_HIGHEST", "SCRIPT_zPTV!_MID", "SCRIPT_zPTV!_LOWEST"],
            "Head & Neck - Bilateral 9 beams":["SCRIPT_CTV", "SCRIPT_PTV_HIGHEST", "SCRIPT_zPTV!_MID", "SCRIPT_zPTV!_LOWEST", "SCRIPT_ZRING"],
            "Head & Neck":["SCRIPT_CTV", "zCTV_Left", "zCTV_Right", "zCTV_Post", "zCTV_Cranial", "SCRIPT_PTV_HIGHEST", "SCRIPT_zPTV!_MID", "SCRIPT_zPTV!_LOWEST"],
            "Esophagus":["SCRIPT_CTV", "SCRIPT_PTV_HIGHEST", "SCRIPT_zPTV!_MID", "SCRIPT_zPTV!_LOWEST"],
            "Thorax - ENLUCA study":["SCRIPT_ICTV_ENLUCA", "SCRIPT_BOOSTp_ENLUCA", "SCRIPT_PTV_HIGHEST", "SCRIPT_zPTV!_MID", "SCRIPT_zPTV!_LOWEST"],
            }
        self.template_target_criteria: dict[str, dict[str, dict[str | int]]] = {
            "SCRIPT_CTV":{"min":{"weight":3000, "dose":"100%", "robust":True}},
            "zCTV_Left":{"min":{"weight":0,"dose":0, "beam":[10,170]}},
            "zCTV_Right":{"min":{"weight":0,"dose":0, "beam":[190,350]}},
            "zCTV_Post":{"min":{"weight":0,"dose":0, "beam":[180]}},
            "SCRIPT_PTV_HIGHEST":{"max_contribution":{"weight":500, "dose":"65%"},
                                  "max":{"weight":3000, "dose":"101%", "robust":True}},
            "SCRIPT_zPTV!_MID":{"max":{"weight":3000, "dose":"100%prescr", "robust":True}},
            "SCRIPT_zPTV!_LOWEST":{"max_contribution":{"weight":500, "dose":"65%"},
                                   "max":{"weight":3000, "dose":"101%", "robust":True}},
            "SCRIPT_ICTV_ENLUCA":{"min":{"weight":3000, "dose":"100%", "robust":True}},
            "SCRIPT_BOOSTp_ENLUCA":{"min":{"weight":3000, "dose":92.5, "robust":True},
                                    "max":{"weight":1000, "dose":94.8, "robust":False}},
            "SCRIPT_ZRING":{"max":{"weight":500, "dose":"95%"}},
            }
        self.template_oar_templates: dict[str, list[str]] = {
            "CNS":["BODY", "BrainStem", "BrainStem_Core", "BrainStem_Surface", "Cochlea_L", "Cochlea_R", "Cornea_L", "Cornea_R", "Eye_L", "Eye_R", "Hippocampus_L", "Hippocampus_R", "Hypothalamus_L", "Hypothalamus_R", 
                   "LacrimalGland_L", "LacrimalGland_R", "Lens_L", "Lens_R", "Mandible", "OpticChiasm", "OpticNerve_L", "OpticNerve_R", "Pituitary", "PVZ", "Retina_L", "Retina_R", "SpinalCord",],
            "Head & Neck":["BODY", "BrainStem", "Cochlea_L", "Cochlea_R", "Cricopharyngeus", "Esophagus_C", "Larynx", "LarynxG", "LarynxSG", "Lips", "Mandible", "OralCavity", 
                           "Parotid_L", "Parotid_R", "PCM_Inf", "PCM_Mid", "PCM_Sup", "SpinalCord", "SubmandGland_L", "SubmandGland_R", "ThyroidGland"],
            "Esophagus":["BODY","Lungs-IGTV", "Heart", "Esophagus", "SpinalCanal", "Chestwall", "Mediastinum", "Trachea", "Bronchi", "Aorta", "BrachialPlexus"],
            "Thorax":["BODY","Lungs-CTV", "Lungs-IGTV", "Heart", "Esophagus", "SpinalCanal", "Chestwall", "Mediastinum", "Trachea", "Bronchi", "Aorta", "BrachialPlexus"]
            }
        self.template_oar_criteria: dict[str, dict[str, dict[str | int]]] = {
            "BODY":{
                "max":{"weight":10000,"dose":"101%"}, #"robust":False,"constraint":False,"beam":[]},
                "dfo":{"weight":10,"high":"100%","low":0,"distance":1}},
            "Brain":{
                "*max":{"weight":0.1,"dose":2},
                "dfo":{"weight":1,"high":"100%","low":0,"distance":1}},
            "BrainStem":{
                "*max":{"weight":0.1,"dose":2},
                "max":{"weight":10,"dose":54},
                "dfo":{"weight":1,"high":"100%","low":0,"distance":1}},
            "BrainStem_Core":{
                "*max":{"weight":0.1,"dose":2},
                "max":{"weight":10,"dose":54}},
            "BrainStem_Surface":{
                "*max":{"weight":0.1,"dose":2},
                "max":{"weight":10,"dose":60}},
            "Cochlea_L":{
                "*maxeud":{"weight":0.1,"dose":2, "a":1},
                "dfo":{"weight":1,"high":"100%","low":0,"distance":1}},
            "Cochlea_R":{
                "*maxeud":{"weight":0.1,"dose":2, "a":1},
                "dfo":{"weight":1,"high":"100%","low":0,"distance":1}},
            "Cornea_L":{
                "*max":{"weight":0.1,"dose":2},
                "max":{"weight":10,"dose":30},
                "dfo":{"weight":1,"high":"100%","low":0,"distance":1}},
            "Cornea_R":{
                "*max":{"weight":0.1,"dose":2},
                "max":{"weight":10,"dose":30},
                "dfo":{"weight":1,"high":"100%","low":0,"distance":1}},
            "Cricopharyngeus":{
                "*maxeud":{"weight":0.1,"dose":2, "a":1},
                "dfo":{"weight":1,"high":"100%","low":0,"distance":1}},
            "Esophagus_C":{
                "*maxeud":{"weight":0.1,"dose":2, "a":1},
                "dfo":{"weight":1,"high":"100%","low":0,"distance":1}},
            "Esophagus":{
                "*maxeud":{"weight":0.1,"dose":2, "a":1},
                "dfo":{"weight":1,"high":"100%","low":0,"distance":1}},
            "Eye_L":{
                "*maxeud":{"weight":0.1,"dose":2, "a":1},
                "dfo":{"weight":1,"high":"100%","low":0,"distance":1}},
            "Eye_R":{
                "*maxeud":{"weight":0.1,"dose":2, "a":1},
                "dfo":{"weight":1,"high":"100%","low":0,"distance":1}},
            "Hippocampus_L":{
                "*maxeud":{"weight":0.1,"dose":2, "a":1},
                "dfo":{"weight":1,"high":"100%","low":0,"distance":1}},
            "Hippocampus_R":{
                "*maxeud":{"weight":0.1,"dose":2, "a":1},
                "dfo":{"weight":1,"high":"100%","low":0,"distance":1}},
            "Hypothalamus_L":{
                "*maxeud":{"weight":0.1,"dose":2, "a":1},
                "dfo":{"weight":1,"high":"100%","low":0,"distance":1}},
            "Hypothalamus_R":{
                "*maxeud":{"weight":0.1,"dose":2, "a":1},
                "dfo":{"weight":1,"high":"100%","low":0,"distance":1}},
            "LacrimalGland_L":{
                "*maxeud":{"weight":0.1,"dose":2, "a":1},
                "dfo":{"weight":1,"high":"100%","low":0,"distance":1}},
            "LacrimalGland_R":{
                "*maxeud":{"weight":0.1,"dose":2, "a":1},
                "dfo":{"weight":1,"high":"100%","low":0,"distance":1}},
            "Larynx":{
                "*maxeud":{"weight":0.1,"dose":2, "a":1},
                "dfo":{"weight":1,"high":"100%","low":0,"distance":1}},
            "LarynxG":{
                "*maxeud":{"weight":0.1,"dose":2, "a":1},
                "dfo":{"weight":1,"high":"100%","low":0,"distance":1}},
            "LarynxSG":{
                "*maxeud":{"weight":0.1,"dose":2, "a":1},
                "dfo":{"weight":1,"high":"100%","low":0,"distance":1}},
            "Lens_L":{
                "*max":{"weight":0.1,"dose":2},
                "max":{"weight":10,"dose":10},
                "dfo":{"weight":1,"high":"100%","low":0,"distance":1}},
            "Lens_R":{
                "*max":{"weight":0.1,"dose":2},
                "max":{"weight":10,"dose":10},
                "dfo":{"weight":1,"high":"100%","low":0,"distance":1}},
            "Lips":{
                "dfo":{"weight":1,"high":"100%","low":0,"distance":1}},
            "Mandible":{
                "dfo":{"weight":1,"high":"100%","low":0,"distance":1}},
            "OralCavity":{
                "*maxeud":{"weight":0.1,"dose":2, "a":1},
                "dfo":{"weight":1,"high":"100%","low":0,"distance":1}},
            "OpticChiasm":{
                "*max":{"weight":0.1,"dose":2},
                "max":{"weight":10,"dose":54},
                "dfo":{"weight":1,"high":"100%","low":0,"distance":1}},
            "OpticNerve_L":{
                "*max":{"weight":0.1,"dose":2},
                "max":{"weight":10,"dose":54},
                "dfo":{"weight":1,"high":"100%","low":0,"distance":1}},
            "OpticNerve_R":{
                "*max":{"weight":0.1,"dose":2},
                "max":{"weight":10,"dose":54},
                "dfo":{"weight":1,"high":"100%","low":0,"distance":1}},
            "Parotid_L":{
                "*maxeud":{"weight":0.1,"dose":2, "a":1},
                "dfo":{"weight":1,"high":"100%","low":0,"distance":1}},
            "Parotid_R":{
                "*maxeud":{"weight":0.1,"dose":2, "a":1},
                "dfo":{"weight":1,"high":"100%","low":0,"distance":1}},
            "PharynxConstr":{
                "*maxeud":{"weight":0.1,"dose":2, "a":1},
                "dfo":{"weight":1,"high":"100%","low":0,"distance":1}},
            "PCM_Inf":{
                "*maxeud":{"weight":0.1,"dose":2, "a":1},
                "dfo":{"weight":1,"high":"100%","low":0,"distance":1}},
            "PCM_Mid":{
                "*maxeud":{"weight":0.1,"dose":2, "a":1},
                "dfo":{"weight":1,"high":"100%","low":0,"distance":1}},
            "PCM_Sup":{
                "*maxeud":{"weight":0.1,"dose":2, "a":1},
                "dfo":{"weight":1,"high":"100%","low":0,"distance":1}},
            "Pituitary":{
                "*maxeud":{"weight":0.1,"dose":2, "a":1},
                "dfo":{"weight":1,"high":"100%","low":0,"distance":1}},
            "PVZ":{
                "*max":{"weight":0.1,"dose":2},
                "max":{"weight":10,"dose":55.6},
                "dfo":{"weight":1,"high":"100%","low":0,"distance":1}},
            "Retina_L":{
                "*max":{"weight":0.1,"dose":2},
                "max":{"weight":10,"dose":45},
                "dfo":{"weight":1,"high":"100%","low":0,"distance":1}},
            "Retina_R":{
                "*max":{"weight":0.1,"dose":2},
                "max":{"weight":10,"dose":45},
                "dfo":{"weight":1,"high":"100%","low":0,"distance":1}},
            "SpinalCord":{
                "*max":{"weight":0.1,"dose":2},
                "max":{"weight":10,"dose":45},
                "dfo":{"weight":1,"high":"100%","low":0,"distance":1}},
            "SubmandGland_L":{
                "*maxeud":{"weight":0.1,"dose":2, "a":1},
                "dfo":{"weight":1,"high":"100%","low":0,"distance":1}},
            "SubmandGland_R":{
                "*maxeud":{"weight":0.1,"dose":2, "a":1},
                "dfo":{"weight":1,"high":"100%","low":0,"distance":1}},
            "ThyroidGland":{
                "*maxeud":{"weight":0.1,"dose":2, "a":1},
                "dfo":{"weight":1,"high":"100%","low":0,"distance":1}},
            }
        
        self.template_optimization_settings: dict[str, dict[str, int | float]] = {
            "CNS":{"ions":30000,
                   "iterations":200,
                   "filtering":40,
                   "robustness":3,
                   "density":3.5,
                   "dosegrid":2,
                   "tolerance":1e-8,
                   },
            "Head & Neck":{"ions":30000,
                           "iterations":200,
                           "filtering":40,
                           "robustness":4,
                           "density":3.5,
                           "dosegrid":2,
                           "tolerance":1e-8,
                           },
            "Esophagus":{"ions":50000,
                         "iterations":100,
                         "filtering":40,
                         "robustness":5,
                         "density":3.5,
                         "dosegrid":2,
                         "tolerance":1e-8,
                         },
            "ENLUCA study":{"ions":50000,
                            "iterations":200,
                            "filtering":40,
                            "robustness":5,
                            "density":3.5,
                            "dosegrid":3,
                            "tolerance":1e-8,
                            },
            }
    #This helper function tries to select the first matching or partly matching template
    def _resolve_closest_template_name(self, active_template_name: str, template_list: dict) -> str:
        if active_template_name in template_list.keys(): return active_template_name
        for study in template_list.keys():
            if study in active_template_name:
                return study
        return ""
    
    #For template based planning
    def template_based(self, main_frame: tk.Frame, extra_frame: tk.Frame, settings: Settings, colors: Color_scheme()):
        self.scale = settings.scale
        self.progressbar.set_status("Preparing templates")
        self.progressbar.update(steps=3, step=1)
        
        #All CTs
        self.rs_examinations = []
        self.rs_examinations_names = []
        try:
            for examination in rs_case.Examinations:
                if examination.EquipmentInfo.Modality == "CT":
                    self.rs_examinations.append(examination)
                    self.rs_examinations_names.append(examination.Name)
        except:
            messagebox.showerror("Error", "Unable to access patient!\nIs the patient loaded?\nTry opening the patient and/or restart the script!")
            return
        self.rs_examinations_names.sort()
        
        #Rois
        self.progressbar.update(steps=3, step=2)
        self.ctv_roi_names = []
        self.roi_names = []
        for roi in rs_case.PatientModel.RegionsOfInterest:
            if roi.Type == "Ctv" and "ctv" in roi.Name.lower():
                self.ctv_roi_names.append(roi.Name)
            self.roi_names.append(roi.Name)
        self.roi_names.sort()
        self.ctv_roi_names.sort(reverse=True)
        try:
            pattern = re.compile(r"^CTV_(\d+)$")
            self.ctv_ctvu_rois = [s for s in self.ctv_roi_names if pattern.fullmatch(s)]
        except:
            self.ctv_ctvu_rois = []
        try:
            pattern = re.compile(r"^CTV_(\d+)$")
            self.ctv_ctvu_dose = [s.split("_")[1] for s in self.ctv_roi_names if pattern.fullmatch(s)]
        except:
            self.ctv_ctvu_dose = []
        
        #Clear old content
        for widget in list(main_frame.winfo_children())+list(extra_frame.winfo_children()):
            widget.destroy()
        
        def on_select_defocus(event = None):
            if not event == None:
                event.widget.selection_clear()
            else:
                self.template_main_frame.focus_set()
            
        #Setup frames
        main_frame.rowconfigure(0, weight=0) #Selection
        main_frame.rowconfigure(1, weight=0) #Navigation
        main_frame.rowconfigure(2, weight=0) #Separator
        main_frame.rowconfigure(3, weight=1) #Template content
        extra_frame.rowconfigure(0, weight=0) #Title and buttons
        extra_frame.rowconfigure(1, weight=1) #Content
        extra_frame.columnconfigure(0, weight=1) #Content
        self.template_main_frame = tk.Frame(main_frame, bg=colors.content_background)
        self.template_main_frame.grid(row=0, column=0, sticky="nsew")
        self.template_navigation_frame = tk.Frame(main_frame, bg=colors.content_background)
        self.template_navigation_frame.grid(row=1, column=0, sticky="nsew", pady=(self.scale(10), 0), padx=self.scale(10))
        self.separator1 = ttk.Separator(main_frame, orient="horizontal", style="InternalSeparator.TSeparator")
        self.separator1.grid(row=2, column=0, padx=self.scale(10), sticky="ew")
        self.template_content_frame = tk.Frame(main_frame, bg=colors.content_background)
        self.template_content_frame.grid(row=3, column=0, sticky="nsew", pady=(0, self.scale(10)), padx=self.scale(10))
        self.template_content_frame.columnconfigure(0, weight=1)
        self.template_content_frame.rowconfigure(0, weight=1)
        for col in range(0, 13):
            if col % 2 == 0:  # button columns
                self.template_navigation_frame.columnconfigure(col, weight=1)
            else:             # separator columns
                self.template_navigation_frame.columnconfigure(col, weight=0)
        
        #When template is selected
        def on_template_change(event = None):
            on_select_defocus(event)
            #Clear old content
            for widget in self.template_content_frame.winfo_children():
                widget.destroy()
            for widget in self.template_navigation_frame.winfo_children():
                widget.destroy()
            for widget in extra_frame.winfo_children():
                widget.destroy()
            
            #Navigation buttons
            self.template_navigation_plan_button = ttk.Button(self.template_navigation_frame, style="ButtonNavigationInternal.TButton", text="New plan", command=lambda: (on_select_defocus(), new_plan()))
            self.template_navigation_plan_button.grid(row=0, column=0, sticky="ew")
            Tooltip(widget=self.template_navigation_plan_button, header=self.template_navigation_plan_button["text"], text="This tab opens a window for \nadding new treatment plans")
            self.separator_nav1 = ttk.Separator(self.template_navigation_frame, orient="vertical", style="InternalSeparator.TSeparator")
            self.separator_nav1.grid(row=0, column=1, sticky="ns")
            self.template_navigation_structure_button = ttk.Button(self.template_navigation_frame, style="ButtonNavigationInternal.TButton", text="Structures", command=lambda: (on_select_defocus(), structure_generation()))
            self.template_navigation_structure_button.grid(row=0, column=2, sticky="ew")
            Tooltip(widget=self.template_navigation_structure_button, header=self.template_navigation_structure_button["text"], text="This tab opens a window for \nadding new structures")
            self.separator_nav2 = ttk.Separator(self.template_navigation_frame, orient="vertical", style="InternalSeparator.TSeparator")
            self.separator_nav2.grid(row=0, column=3, sticky="ns")
            self.template_navigation_beams_button = ttk.Button(self.template_navigation_frame, style="ButtonNavigationInternal.TButton", text="Beams", command=lambda: (on_select_defocus(), beam_generation()))
            self.template_navigation_beams_button.grid(row=0, column=4, sticky="ew")
            Tooltip(widget=self.template_navigation_beams_button, header=self.template_navigation_beams_button["text"], text="This tab opens a window for \nadding beams to plans")
            self.separator_nav3 = ttk.Separator(self.template_navigation_frame, orient="vertical", style="InternalSeparator.TSeparator")
            self.separator_nav3.grid(row=0, column=5, sticky="ns")
            self.template_navigation_optim_button = ttk.Button(self.template_navigation_frame, style="ButtonNavigationInternal.TButton", text="Optimization", command=lambda: (on_select_defocus(), optimization()))
            self.template_navigation_optim_button.grid(row=0, column=6, sticky="ew")
            Tooltip(widget=self.template_navigation_optim_button, header=self.template_navigation_optim_button["text"], text="This tab opens a window for \nadding beams to plans")
            self.separator_nav4 = ttk.Separator(self.template_navigation_frame, orient="vertical", style="InternalSeparator.TSeparator")
            self.separator_nav4.grid(row=0, column=7, sticky="ns")
            self.template_navigation_clinicalgoals_button = ttk.Button(self.template_navigation_frame, style="ButtonNavigationInternal.TButton", text="ClinicalGoals", command=lambda: (on_select_defocus(), clinicalgoals()))
            self.template_navigation_clinicalgoals_button.grid(row=0, column=8, sticky="ew")
            Tooltip(widget=self.template_navigation_clinicalgoals_button, header=self.template_navigation_clinicalgoals_button["text"], text="This tab opens a window for \nadding clinical goals")
            self.separator_nav5 = ttk.Separator(self.template_navigation_frame, orient="vertical", style="InternalSeparator.TSeparator")
            self.separator_nav5.grid(row=0, column=9, sticky="ns")
            self.template_navigation_leteval_button = ttk.Button(self.template_navigation_frame, style="ButtonNavigationInternal.TButton", text="*LETeval*", command=lambda: (on_select_defocus()))
            self.template_navigation_leteval_button.grid(row=0, column=10, sticky="ew")
            Tooltip(widget=self.template_navigation_leteval_button, header=self.template_navigation_leteval_button["text"], text="DO NOT USE \nThis tab opens a window for \nevaluating LET to OAR", delay=0)
            self.separator_nav6 = ttk.Separator(self.template_navigation_frame, orient="vertical", style="InternalSeparator.TSeparator")
            self.separator_nav6.grid(row=0, column=11, sticky="ns")
            self.template_navigation_collison_button = ttk.Button(self.template_navigation_frame, style="ButtonNavigationInternal.TButton", text="*CollisionCheck*", command=lambda: (on_select_defocus()))
            self.template_navigation_collison_button.grid(row=0, column=12, sticky="ew")
            Tooltip(widget=self.template_navigation_collison_button, header=self.template_navigation_collison_button["text"], text="DO NOT USE \nThis tab opens a window for \nsimulating collisions", delay=0)
            
        
        #New plan menu
        def new_plan():
            self.progressbar.update(steps=2, step=0)
            
            #Make new plan
            def _create_new_plan():
                global rs_examination
                self.progressbar.set_status("Validating parameters")
                self.progressbar.update(steps=5, step=1)
                if len(self.newplan_name_variable.get()) < 2 or not self.newplan_exam_variable.get() or not self.newplan_fractions_variable.get() or not self.newplan_presc_dose_variable.get() or self.newplan_name_variable.get() in self.plan_names: 
                    messagebox.showerror("Error", "Missing inputs or plan name already exists!")
                    return
                try:
                    #Plan and beamset
                    self.progressbar.set_status("Creating plan")
                    plan = rs_case.AddNewPlan(PlanName=self.newplan_name_variable.get(), ExaminationName=self.newplan_exam_variable.get(), PlannedBy=self.newplan_planner_variable.get(), Comment=self.newplan_comment_variable.get())
                    self.progressbar.update(steps=5, step=2)
                    self.progressbar.set_status("Creating beamset")
                    beam_set = plan.AddNewBeamSet(Name=self.newplan_name_variable.get(), ExaminationName=self.newplan_exam_variable.get(), MachineName=self.newplan_machine_variable.get(), Modality="Protons", 
                                                  TreatmentTechnique="ProtonPencilBeamScanning", PatientPosition="HeadFirstSupine", NumberOfFractions=self.newplan_fractions_variable.get(), RbeModelName="Constant 1.1")
                                                  #ToleranceTableLabel=self.newplan_tolerancetable_variable.get())
                    self.progressbar.set_status("Setting dosegrid")
                    beam_set.SetDefaultDoseGrid(VoxelSize = {'x':0.2,'y':0.2,'z':0.2})
                    self.progressbar.update(steps=5, step=3)
                    
                    #Open plan
                    self.progressbar.set_status("Saving patient")
                    rs_patient.Save()
                    plan.SetCurrent()
                    rs_examination = cc.get_current("Examination")
                    self.progressbar.update(steps=5, step=4)
                    
                    #Prescription
                    self.progressbar.set_status("Adding prescription")
                    prescription_dose = self.newplan_presc_dose_variable.get()
                    try:
                        prescription_cleaned = float(str(prescription_dose).replace(",", "."))
                    except (ValueError, AttributeError):
                        prescription_cleaned = None
                    prescription_normalization_type = "MedianDose"
                    prescription_dose_volume = None
                    print(prescription_dose, prescription_cleaned, prescription_normalization_type)
                    roiName=self.newplan_presc_roi_variable.get()
                    if self.study:
                        match self.study_parameters.plan_prescription[self.study].get("type"):
                            case "Dmedian" | "D50%":
                                prescription_normalization_type = "MedianDose"
                            case "Dmin" | "D100%":
                                prescription_normalization_type = "DoseAtVolume"
                                prescription_dose_volume = 100
                            case "D98%":
                                #prescription_normalization_type = "NearMinimumDose"
                                prescription_normalization_type = "DoseAtVolume"
                                prescription_dose_volume = 98
                            case _:
                                prescription_normalization_type = "MedianDose"
                        print(prescription_normalization_type, prescription_dose_volume)
                        if roiName and not prescription_cleaned is None:
                            try:
                                plan.BeamSets[0].AddRoiPrescriptionDoseReference(RoiName=self.newplan_presc_roi_variable.get(), 
                                                                                 PrescriptionType=prescription_normalization_type, 
                                                                                 DoseVolume=prescription_dose_volume, 
                                                                                 Description=self.newplan_presc_roi_variable.get(), 
                                                                                 DoseValue=100*prescription_cleaned)
                                plan.BeamSets[0].Prescription.Description = self.newplan_presc_roi_variable.get()
                                plan.BeamSets[0].SetAutoScaleToPrimaryPrescription(AutoScale=True)
                            except:
                                messagebox.showerror("Unable to set prescription", "Unable to set prescription. \nPlease set it manually.")
                        else:
                            print("Prescription was not set due to missing target or no dose.")
                    else:
                        try:
                            plan.BeamSets[0].AddRoiPrescriptionDoseReference(RoiName=self.newplan_presc_roi_variable.get(), 
                                                                             PrescriptionType=prescription_normalization_type, 
                                                                             Description=self.newplan_presc_roi_variable.get(), 
                                                                             DoseValue=100*prescription_cleaned)
                            plan.BeamSets[0].Prescription.Description = self.newplan_presc_roi_variable.get()
                            plan.BeamSets[0].SetAutoScaleToPrimaryPrescription(AutoScale=True)
                        except:
                            messagebox.showerror("Unable to set prescription", "Unable to set prescription. \nPlease set it manually.")
                    
                    #Update current
                    self.plan_list = rs_case.TreatmentPlans
                    for plan in self.plan_list:
                        self.plan_names.append(plan.Name)
                    self.plan_name.set(self.newplan_name_variable.get())
                    structure_generation() #Go to next
                    self.progressbar.update(steps=5, step=5)
                except Exception as e:
                    print(e)
                
                #Cleanup
                self.progressbar.set_status("")
                self.progressbar.clear()
                
            #New plan window
            for widget in list(self.template_content_frame.winfo_children())+list(extra_frame.winfo_children()):
                widget.destroy()
            self.progressbar.set_status("Opening window")
            self.progressbar.update(steps=2, step=1)
            self.newplan_upper_frame = tk.Frame(self.template_content_frame, bg=colors.contentinterior_background)
            self.newplan_upper_frame.grid(row=0, column=0, sticky="nsew")
            self.newplan_upper_frame.columnconfigure(0, weight=1)
            self.newplan_upper_frame.rowconfigure(0, weight=0)
            self.newplan_upper_frame.rowconfigure(1, weight=0)
            self.newplan_upper_frame.rowconfigure(2, weight=1)
            self.newplan_plan_label1 = ttk.Label(self.newplan_upper_frame, text="Plan", style="HeaderInterior.TLabel")
            self.newplan_plan_label1.grid(row=0, column=0, padx=(self.scale(5),self.scale(100)), pady=self.scale(5), sticky="nw")
            self.newplan_start_button = ttk.Button(self.newplan_upper_frame, style="Start.TButton", text="Verify & Continue", command=lambda: (on_select_defocus(), _create_new_plan()))
            self.newplan_start_button.grid(row=0, column=0, padx=self.scale(5), pady=self.scale(5), sticky="e")
            Tooltip(widget=self.newplan_start_button, header=self.newplan_start_button["text"], text="This button starts the following process: \n - Check if values are valid \n - Creates a new plan in Raystation \n - Selects the new plan \n - Continues to the structure module")
            self.newplan_separator1 = ttk.Separator(self.newplan_upper_frame, orient="horizontal", style="InternalSeparator.TSeparator").grid(row=1, column=0, padx=0, pady=0, sticky="ew")
            #Scrollable Frame
            self.newplan_frame_scroll = ScrollableFrame(self.newplan_upper_frame, colors, inner=True, invisible_scrollbar=False)
            self.newplan_frame_scroll.grid(row=2, column=0, sticky="nsew")
            self.newplan_frame_scroll.columnconfigure(0, weight=1)
            self.newplan_frame_scroll.inner_frame.columnconfigure(0, weight=1)
            self.newplan_frame_scroll.inner_frame.rowconfigure(0, weight=1)
            #Inner frame
            self.newplan_frame = tk.Frame(self.newplan_frame_scroll.inner_frame, bg=colors.contentinterior_background)
            self.newplan_frame.grid(row=0, column=0, sticky="nsew")
            self.newplan_frame.columnconfigure(0, weight=0) #Titles and names
            self.newplan_frame.columnconfigure(1, weight=1) #Content
            #Name
            self.newplan_name_label = ttk.Label(self.newplan_frame, text="Plan name", style="ContentInterior.TLabel")
            self.newplan_name_label.grid(row=1, column=0, padx=self.scale(5), pady=self.scale(5), sticky="ne")
            self.newplan_name_variable = tk.Variable()
            self.newplan_name_entry = ttk.Entry(self.newplan_frame, textvariable=self.newplan_name_variable, style="Entry1.TEntry", width=self.scale(30))
            self.newplan_name_entry.grid(row=1, column=1, padx=self.scale(5), pady=self.scale(5), sticky="nw")
            name = self._resolve_closest_template_name(self.template_name.get(), self.template_names)
            if name:
                self.newplan_name_variable.set(self.template_names[name])
            #Examination
            self.newplan_exam_label = ttk.Label(self.newplan_frame, text="Examination", style="ContentInterior.TLabel")
            self.newplan_exam_label.grid(row=2, column=0, padx=self.scale(5), pady=self.scale(5), sticky="ne")
            self.newplan_exam_variable = tk.Variable()
            self.newplan_exam_combobox = ttk.Combobox(self.newplan_frame, style="ComboboxInterior.TCombobox", textvariable=self.newplan_exam_variable, values=self.rs_examinations_names, width=self.scale(50), state="readonly")
            self.newplan_exam_combobox.configure(font=settings.combointerior_font)
            self.newplan_exam_combobox.grid(row=2, column=1, padx=self.scale(5), pady=self.scale(5), sticky="nw")
            self.newplan_exam_combobox.bind("<<ComboboxSelected>>", on_select_defocus)
            try:
                most_recent_valid_examination = max((e for e in self.rs_examinations if not any(x in e.Name.lower() for x in ["cbct","virtual","corrected","kontroll","control"]) and e.GetExaminationDateTime() is not None), key=lambda e: e.GetExaminationDateTime(),default=None)
                self.newplan_exam_variable.set(most_recent_valid_examination.Name)
            except:
                pass
            #Planner
            self.newplan_planner_label = ttk.Label(self.newplan_frame, text="Planner", style="ContentInterior.TLabel")
            self.newplan_planner_label.grid(row=3, column=0, padx=self.scale(5), pady=self.scale(5), sticky="ne")
            self.newplan_planner_variable = tk.Variable()
            self.newplan_planner_entry = ttk.Entry(self.newplan_frame, textvariable=self.newplan_planner_variable, style="Entry1.TEntry", width=self.scale(30))
            self.newplan_planner_entry.grid(row=3, column=1, padx=self.scale(5), pady=self.scale(5), sticky="nw")
            #Comment
            self.newplan_comment_label = ttk.Label(self.newplan_frame, text="Comment", style="ContentInterior.TLabel")
            self.newplan_comment_label.grid(row=4, column=0, padx=self.scale(5), pady=self.scale(5), sticky="ne")
            self.newplan_comment_variable = tk.Variable()
            self.newplan_comment_entry = ttk.Entry(self.newplan_frame, textvariable=self.newplan_comment_variable, style="Entry1.TEntry", width=self.scale(60))
            self.newplan_comment_entry.grid(row=4, column=1, padx=self.scale(5), pady=self.scale(5), sticky="nw")
            #Beamset - Machine
            machine_db = cc.get_current('MachineDB')
            machines = machine_db.QueryCommissionedMachineInfo(Filter = {"IsIonMachine":True, "IsDeprecated":False})
            machines_list = [item.get("Name") for item in machines]
            self.newplan_machine_label = ttk.Label(self.newplan_frame, text="Machine", style="ContentInterior.TLabel")
            self.newplan_machine_label.grid(row=5, column=0, padx=self.scale(5), pady=(self.scale(30),self.scale(5)), sticky="ne")
            self.newplan_machine_variable = tk.Variable()
            self.newplan_machine_combobox = ttk.Combobox(self.newplan_frame, style="ComboboxInterior.TCombobox", textvariable=self.newplan_machine_variable, values=machines_list, width=self.scale(25), state="readonly")
            self.newplan_machine_combobox.configure(font=settings.combointerior_font)
            self.newplan_machine_combobox.grid(row=5, column=1, padx=self.scale(5), pady=(self.scale(30),self.scale(5)), sticky="nw")
            self.newplan_machine_combobox.bind("<<ComboboxSelected>>", on_select_defocus)
            if "SB9_2025" in machines_list:
                self.newplan_machine_variable.set("SB9_2025")
            elif "SB9_2025_R" in machines_list:
                self.newplan_machine_variable.set("SB9_2025_R")
            #ToleranceTable
            self.newplan_tolerancetable_label = ttk.Label(self.newplan_frame, text="Tol.Table", style="ContentInterior.TLabel")
            self.newplan_tolerancetable_label.grid(row=6, column=0, padx=self.scale(5), pady=self.scale(5), sticky="ne")
            self.newplan_tolerancetable_variable = tk.Variable()
            self.newplan_tolerancetable_combobox = ttk.Combobox(self.newplan_frame, style="ComboboxInterior.TCombobox", textvariable=self.newplan_tolerancetable_variable, values=["Proton_Maske"], width=self.scale(25), state="readonly")
            self.newplan_tolerancetable_combobox.configure(font=settings.combointerior_font)
            self.newplan_tolerancetable_combobox.grid(row=6, column=1, padx=self.scale(5), pady=self.scale(5), sticky="nw")
            self.newplan_tolerancetable_combobox.bind("<<ComboboxSelected>>", on_select_defocus)
            self.newplan_tolerancetable_variable.set("Proton_Maske")
            #Number of fractions
            self.newplan_fractions_label = ttk.Label(self.newplan_frame, text="Nr of fractions", style="ContentInterior.TLabel")
            self.newplan_fractions_label.grid(row=7, column=0, padx=self.scale(5), pady=self.scale(5), sticky="ne")
            self.newplan_fractions_variable = tk.Variable()
            self.newplan_fractions_entry = ttk.Entry(self.newplan_frame, textvariable=self.newplan_fractions_variable, style="Entry1.TEntry", width=self.scale(10))
            self.newplan_fractions_entry.grid(row=7, column=1, padx=self.scale(5), pady=self.scale(5), sticky="nw")
            #Primary prescription
            #First check if predefined study setting should be used, else attempt automatic detection
            self.study = self._resolve_closest_template_name(self.template_name.get(), self.study_parameters.plan_prescription)
            def _fill_prescribed_dose(roi: str):
                if self.study:
                    active_study_prescription = self.study_parameters.plan_prescription[self.study]
                    self.newplan_presc_roi_variable.set(active_study_prescription.get("target") if active_study_prescription.get("target") in self.roi_names else "")
                    self.newplan_presc_dose_variable.set(active_study_prescription.get("dose"))
                    self.newplan_fractions_variable.set(active_study_prescription.get("fractions"))
                    print("SCRIPT: Planning -> Templates -> Newplan: Study prescription was used!")
                    return
                pattern = re.compile(r"(\d+)$")
                match = pattern.search(roi)
                if match:
                    self.newplan_presc_dose_variable.set(float(match.group(1)))
                    if not self.newplan_fractions_variable.get():
                        dose_var_cleaned = float(str(self.newplan_presc_dose_variable.get()).replace(",","."))
                        if "CNS" in self.template_name.get():
                            check_sub2Gyfx = dose_var_cleaned/1.8
                            if check_sub2Gyfx == int(check_sub2Gyfx):
                                self.newplan_fractions_variable.set(check_sub2Gyfx)
                            else:
                                self.newplan_fractions_variable.set(int(dose_var_cleaned/2))
                        else:
                            self.newplan_fractions_variable.set(int(dose_var_cleaned/2))
                else:
                    self.newplan_presc_dose_variable.set("")
                
            self.newplan_presc_label1 = ttk.Label(self.newplan_frame, text="Primary prescription", style="HeaderInterior.TLabel")
            self.newplan_presc_label1.grid(row=8, column=0, padx=self.scale(5), pady=(self.scale(30),self.scale(5)), sticky="nw")
            self.newplan_presc_roi_label1 = ttk.Label(self.newplan_frame, text="Roi", style="ContentInterior.TLabel")
            self.newplan_presc_roi_label1.grid(row=9, column=0, padx=(self.scale(30),self.scale(5)), pady=self.scale(5), sticky="ne")
            self.newplan_presc_roi_variable = tk.Variable()
            self.newplan_presc_roi_combobox = ttk.Combobox(self.newplan_frame, style="ComboboxInterior.TCombobox", textvariable=self.newplan_presc_roi_variable, values=self.ctv_roi_names, width=self.scale(50), state="readonly")
            self.newplan_presc_roi_combobox.configure(font=settings.combointerior_font)
            self.newplan_presc_roi_combobox.grid(row=9, column=1, padx=self.scale(5), pady=self.scale(5), sticky="nw")
            self.newplan_presc_roi_combobox.bind("<<ComboboxSelected>>", lambda event: (on_select_defocus(event), _fill_prescribed_dose(self.newplan_presc_roi_variable.get())))
            prescription_dose_type = "Median dose" if not self.study else self.study_parameters.plan_prescription[self.study].get("type", "Dose")
            self.newplan_presc_dose_label = ttk.Label(self.newplan_frame, text=prescription_dose_type, style="ContentInterior.TLabel")
            self.newplan_presc_dose_label.grid(row=10, column=0, padx=self.scale(5), pady=self.scale(5), sticky="ne")
            self.newplan_presc_dose_variable = tk.Variable()
            self.newplan_presc_dose_entry = ttk.Entry(self.newplan_frame, textvariable=self.newplan_presc_dose_variable, style="Entry1.TEntry", width=self.scale(10))
            self.newplan_presc_dose_entry.grid(row=10, column=1, padx=self.scale(5), pady=self.scale(5), sticky="nw")
            if True: #try:
                pattern = re.compile(r".*CTV_(\d+)$")
                matches = [(s, int(pattern.fullmatch(s).group(1))) for s in self.ctv_roi_names if pattern.fullmatch(s)]
                self.newplan_presc_roi_variable.set(max(matches, key=lambda x: x[1])[0] if matches else None)
                _fill_prescribed_dose(self.newplan_presc_roi_variable.get())
                if str(self.newplan_presc_dose_variable.get()).replace(",",".") and not self.newplan_fractions_variable.get():
                    self.newplan_fractions_variable.set(int(str(self.newplan_presc_dose_variable.get()).replace(",",".")/2))
            #except:
            #    pass
            self.progressbar.update(steps=2, step=2)
            self.progressbar.set_status("")
            self.progressbar.clear()
        
        #Structure menu
        def structure_generation():
            global rs_examination
            self.progressbar.set_status("Scanning rois")
            self.progressbar.update(steps=2, step=0)
            
            #Remove focus on selection
            def on_checkbox_clicked():
                self.structures_frame.focus_set()
                
            #Filter structurelist based on template selected
            def _get_structures_for_template(template_name: str, structure_specs) -> dict[str, _StructureSpec]:
                names = self.template_rois.get(template_name, [])
                if not names:
                    for template in self.template_rois.keys():
                        if template in template_name:
                            names = self.template_rois.get(template, [])
                            break
                        
                structures = {name: structure_specs[name] for name in names if name in structure_specs}
                if "zRing_" in names:
                    for name in structure_specs.keys():
                        if "zRing_" in name and name not in structures.keys():
                            structures[name] = structure_specs[name]#[0]
                            names.append(name)
                    names.remove("zRing_")
                
                return structures
            
            #Set enabled or diabled, and determine reasoning
            def _evaluate_structures(active_specs, existing_structures):
                for spec in active_specs.values():
                    spec.should_create_reasoning = ["0", "0", "0"]
                    spec.should_create = False
                    if spec.should_create_override == True: 
                        spec.should_create = False
                        spec.should_create_reasoning[2] = "1"
                    
                    existing = existing_structures.get(spec.name)
                    if existing is None:
                        spec.should_create = True if spec.should_create_override==False else False
                        continue
                    else:
                        spec.should_create_reasoning[0] = "1"
                    _, is_contoured = existing
                    
                    if spec.operator and not is_contoured:
                        spec.should_create = True if spec.should_create_override==False else False
                    else:
                        if spec.name == "BODY": #Remove holes in body
                            spec.should_create = True
                        else:
                            spec.should_create = False
                        spec.should_create_reasoning[1] = "1"
            
            #Update backend based on selections
            def _sync_gui_to_model():
                for name, var in self.structure_vars.items():
                    active_specs[name].should_create = var.get()
                    
            #Execute operations
            def _create_rois():
                if not self.selected_plan:
                    messagebox.showerror("Error", "Plan not selected!")
                progresslengthtotal = len(structure_specs.values()) + 2
                progress_step = 0
                self.progressbar.set_status("Processing rois")
                self.progressbar.update(steps=progresslengthtotal, step=progress_step)
                
                #Update backend based on selections
                _sync_gui_to_model()
                
                #Execute operations
                for spec in structure_specs.values():
                    progress_step += 1
                    self.progressbar.update(steps=progresslengthtotal, step=progress_step)
                    if not spec.should_create:
                        continue
                    #Create new struct
                    if not spec.name in self.roi_names:
                        tempObj = rs_case.PatientModel.CreateRoi(Name=spec.name, Color=spec.color, Type=spec.type)
                        self.roi_geometry_dict[spec.name] = [tempObj,False]
                    else:
                        tempObj = self.roi_geometry_dict[spec.name][0]
                    
                    #Contour
                    if tempObj and spec.operator != None:
                        #try:
                        spec.operator()
                        #except Exception as e:
                        #    messagebox.showerror("Error", f"Failed to execute operator for {spec.name}: \n{e}")
                self.progressbar.update(steps=progresslengthtotal, step=progresslengthtotal)
                if self.structures_BOX_operator_active:
                    if messagebox.askyesno("Delete BOX", "Structure creation completed! \nDelete the BOX now?"):
                        rs_case.PatientModel.RegionsOfInterest["zzBOX"].DeleteRoi()
                structure_generation() #Refresh page
                self.progressbar.set_status("")
                self.progressbar.clear()
            
            #Shift structure
            self.box_shift_enabled = True
            self.box_shift_parameters = {
                "zCTV_Left": ["left", -1.5],
                "zCTV_Right": ["right", -1.5],
                "zCTV_Post": ["up", 0],
                "zAvoid_Chin": ["up", 0],
                "zAvoid_Shoulder": ["down", 1]}
            def _box_shift(onRoi: str):
                if onRoi in self.box_shift_parameters.keys():
                    direction, margin = self.box_shift_parameters.get(onRoi)
                    try:
                        BOX_roi = self.selected_plan.BeamSets[0].DependentSubStructureSet.RoiStructures["zzBOX"]
                        self.box_shift_isocenter = _get_center_of_roi(self.selected_plan.BeamSets[0], "BODY")
                        self.box_shift_isocenter_target = _get_center_of_roi(self.selected_plan.BeamSets[0], "CTVu")
                        _shift_roi_to_direction(BOX_roi, rs_examination, self.box_shift_isocenter, direction, margin=margin, direction_iso=self.box_shift_isocenter_target)
                    except Exception as e:
                        print(f"Unable to shift box around isocenter. Error = \n{e}")
            
            #Removes hoes in specified structure. Typical for BODY/External.
            def _remove_holes(onRoi: str):
                with cc.CompositeAction(f'Remove holes ({onRoi})'):
                    tempObj = self.selected_plan.BeamSets[0].GetStructureSet()
                    tempObj.SimplifyContours(RoiNames=[onRoi], RemoveHoles3D=True)
            
            #Function for union/copying structs
            def _structure_union(onRoi: str, withRoi: list[str], optional_BOX_operator: bool = False):
                if onRoi == None or withRoi == None or withRoi == []: return
                tempObj = self.roi_geometry_dict[onRoi][0]
                temp_exam = cc.get_current("Examination")
                #Check for missing components of withRoi
                withRoi = [ROI for ROI in withRoi if any(obj.Name == ROI for obj in rs_case.PatientModel.RegionsOfInterest)]
                if withRoi == []: return #if components are missing, skip
                #Perform operation
                if optional_BOX_operator and self.structures_BOX_operator_active:
                    if self.box_shift_enabled: _box_shift(onRoi=onRoi)
                    self.root.iconify()
                    cc.await_user_input(f"\tBOX operation for [{onRoi}]\n\nThe structure will be cropped to the intersection of the BOX.\nMove the BOX structure to the correct posision and press [resume] to continue")
                    self.root.deiconify()
                    self.root.lift()
                    self.root.focus_force()
                    self.root.update_idletasks()
                    self.structures_frame.update_idletasks()
                    with cc.CompositeAction(f'Union operation ({onRoi})'):
                        tempObj.CreateAlgebraGeometry(Examination=temp_exam, Algorithm="Auto", 
                                                      ExpressionA={'Operation': "Union", 'SourceRoiNames': withRoi,
                                                                   'MarginSettings': { 'Type': "Expand", 'Superior': 0, 'Inferior': 0, 'Anterior': 0, 'Posterior': 0, 'Right': 0, 'Left': 0 } }, 
                                                      ExpressionB={'Operation': "Union", 'SourceRoiNames': ["zzBOX"], 
                                                                   'MarginSettings': { 'Type': "Expand", 'Superior': 0, 'Inferior': 0, 'Anterior': 0, 'Posterior': 0, 'Right': 0, 'Left': 0 } }, 
                                                      ResultOperation="Intersection", ResultMarginSettings={ 'Type': "Expand", 'Superior': 0, 'Inferior': 0, 'Anterior': 0, 'Posterior': 0, 'Right': 0, 'Left': 0 })
                else:
                    with cc.CompositeAction(f'Union operation ({onRoi})'):
                        tempObj.CreateAlgebraGeometry(Examination=temp_exam, Algorithm="Auto", 
                                                      ExpressionA={'Operation': "Union", 'SourceRoiNames': withRoi,
                                                                   'MarginSettings': { 'Type': "Expand", 'Superior': 0, 'Inferior': 0, 'Anterior': 0, 'Posterior': 0, 'Right': 0, 'Left': 0 } }, 
                                                      ExpressionB={'Operation': "Union", 'SourceRoiNames': [], 
                                                                   'MarginSettings': { 'Type': "Expand", 'Superior': 0, 'Inferior': 0, 'Anterior': 0, 'Posterior': 0, 'Right': 0, 'Left': 0 } }, 
                                                      ResultOperation="None", ResultMarginSettings={ 'Type': "Expand", 'Superior': 0, 'Inferior': 0, 'Anterior': 0, 'Posterior': 0, 'Right': 0, 'Left': 0 })
            
            def _crop_structure(onRoi: str, cropRoi: list[str], withRoi: list[str]):
                if onRoi == None or withRoi == None or withRoi == [] or cropRoi == None or cropRoi == []: return
                tempObj = self.roi_geometry_dict[onRoi][0]
                temp_exam = cc.get_current("Examination")
                #Check for missing components
                for ROI in cropRoi:
                    if not any(obj.Name == ROI for obj in rs_case.PatientModel.RegionsOfInterest):
                        cropRoi.remove(ROI)
                for ROI in withRoi:
                    if not any(obj.Name == ROI for obj in rs_case.PatientModel.RegionsOfInterest):
                        withRoi.remove(ROI)
                if withRoi == [] or cropRoi == []: return #if components are missing, skip
                with cc.CompositeAction(f'Crop operation ({onRoi})'):
                    tempObj.CreateAlgebraGeometry(Examination=temp_exam, Algorithm="Auto", 
                                                  ExpressionA={'Operation': "Union", 'SourceRoiNames': cropRoi,
                                                               'MarginSettings': { 'Type': "Expand", 'Superior': 0, 'Inferior': 0, 'Anterior': 0, 'Posterior': 0, 'Right': 0, 'Left': 0 } }, 
                                                  ExpressionB={'Operation': "Union", 'SourceRoiNames': withRoi, 
                                                               'MarginSettings': { 'Type': "Expand", 'Superior': 0, 'Inferior': 0, 'Anterior': 0, 'Posterior': 0, 'Right': 0, 'Left': 0 } }, 
                                                  ResultOperation="Subtraction", ResultMarginSettings={ 'Type': "Expand", 'Superior': 0, 'Inferior': 0, 'Anterior': 0, 'Posterior': 0, 'Right': 0, 'Left': 0 })
            
            def _add_wall_on_structure(onRoi: str, fromRoi: list[str], margin_external: float | int = 0, margin_internal: float | int = 0, crop_to_roi: list[str] = None, crop_to_roi_margin: float | int = 0):
                """
                A wall/donut is created from [fromRoi] and placed on [onRoi] (can be the same structure).
                External margin is the outermost edge of the wall. Positive values extends the wall outwards.
                Internal margin is the innermost egde of the wall. Positive values extends the wall outwards.
                Internal margin must be less or equal than External margin.
                """
                if onRoi == None or fromRoi == None or fromRoi == [] or margin_external < margin_internal: return
                tempObj = self.roi_geometry_dict[onRoi][0]
                temp_exam = cc.get_current("Examination")
                #Check for missing components
                for ROI in fromRoi:
                    if not any(obj.Name == ROI for obj in rs_case.PatientModel.RegionsOfInterest):
                        fromRoi.remove(ROI)
                if fromRoi == []: return #if components are missing, skip
                #Process margins
                def _margin_info(value):
                    return ("Expand", value) if value >= 0 else ("Contract", abs(value))
                margin_type1, margin_external = _margin_info(margin_external/10)
                margin_type2, margin_internal = _margin_info(margin_internal/10)
                print(margin_type1, margin_external)
                print(margin_type2, margin_internal)
                with cc.CompositeAction(f'Wall operation ({onRoi})'):
                    tempObj.CreateAlgebraGeometry(Examination=temp_exam, Algorithm="Auto", 
                                                  ExpressionA={'Operation': "Union", 'SourceRoiNames': fromRoi,
                                                               'MarginSettings': {'Type': margin_type1, 'Superior': margin_external, 'Inferior': margin_external, 
                                                                                  'Anterior': margin_external, 'Posterior': margin_external, 'Right': margin_external, 'Left': margin_external}}, 
                                                  ExpressionB={'Operation': "Union", 'SourceRoiNames': fromRoi, 
                                                               'MarginSettings': {'Type': margin_type2, 'Superior': margin_internal, 'Inferior': margin_internal, 
                                                                                  'Anterior': margin_internal, 'Posterior': margin_internal, 'Right': margin_internal, 'Left': margin_internal}}, 
                                                  ResultOperation="Subtraction", ResultMarginSettings={ 'Type': "Expand", 'Superior': 0, 'Inferior': 0, 'Anterior': 0, 'Posterior': 0, 'Right': 0, 'Left': 0 })
                
                if crop_to_roi:
                    r = crop_to_roi_margin/10
                    with cc.CompositeAction(f'Crop operation ({onRoi})'):
                        tempObj.CreateAlgebraGeometry(Examination=temp_exam, Algorithm="Auto", 
                                                      ExpressionA={'Operation': "Union", 'SourceRoiNames': [onRoi],
                                                                   'MarginSettings': { 'Type': "Expand", 'Superior': 0, 'Inferior': 0, 'Anterior': 0, 'Posterior': 0, 'Right': 0, 'Left': 0 } }, 
                                                      ExpressionB={'Operation': "Union", 'SourceRoiNames': crop_to_roi, 
                                                                   'MarginSettings': { 'Type': "Expand", 'Superior': r, 'Inferior': r, 'Anterior': r, 'Posterior': r, 'Right': r, 'Left': r } }, 
                                                      ResultOperation="Subtraction", ResultMarginSettings={ 'Type': "Expand", 'Superior': 0, 'Inferior': 0, 'Anterior': 0, 'Posterior': 0, 'Right': 0, 'Left': 0 })
                
            def _box_operator_structure(onRoi: str, size: int | str = "BODY", margin: int = 2):
                """
                A box is created and placed on [onRoi] with [size] equal to the BODY structure unless specified, with extra [margin].
                """
                self.structures_BOX_operator_active = messagebox.askyesno(
                    "BOX operation", f"A BOX of size={size} is about to be created. \n\nWould you like to use the BOX on supported operators of other structures?")
                temp_exam = cc.get_current("Examination")
                center_position = _get_center_of_roi(self.selected_plan.BeamSets[0], "BODY")
                print(center_position)
                with cc.CompositeAction('Create box ROI (zzBOX)'):
                    tempObj = rs_case.PatientModel.RegionsOfInterest[onRoi]
                    if size == "BODY": #Based on body shape
                        BODY_boundingbox_min, BODY_boundingbox_max = self.selected_plan.BeamSets[0].DependentSubStructureSet.RoiStructures["BODY"].GetBoundingBox()
                        dx, dy, dz = (ceil(abs(BODY_boundingbox_max[k] - BODY_boundingbox_min[k]) + margin) for k in ("x", "y", "z"))
                        tempObj.CreateBoxGeometry(Size={ 'x': dx, 'y': dy, 'z': dz }, Examination=temp_exam, Center=center_position, Representation="TriangleMesh", VoxelSize=None)
                    else: #Cube type
                        tempObj.CreateBoxGeometry(Size={ 'x': size, 'y': size, 'z': size }, Examination=temp_exam, Center=center_position, Representation="TriangleMesh", VoxelSize=None)
                
            #Clean frames, add new
            for widget in list(self.template_content_frame.winfo_children())+list(extra_frame.winfo_children()):
                widget.destroy()
            self.structures_frame = tk.Frame(self.template_content_frame, bg=colors.contentinterior_background)
            self.structures_frame.grid(row=0, column=0, sticky="nsew")
            self.structures_frame.columnconfigure(0, weight=0) #Titles and names
            self.structures_frame.columnconfigure(1, weight=0) #Content
            self.structures_frame.columnconfigure(2, weight=1) #Content
            self.structures_frame.columnconfigure(3, weight=0) #Button+State
            #Title
            self.structures_label1 = ttk.Label(self.structures_frame, text="Assisting structures", style="HeaderInterior.TLabel")
            self.structures_label1.grid(row=0, column=0, padx=self.scale(5), pady=self.scale(5), sticky="nw")
            self.structures_start_button = ttk.Button(self.structures_frame, style="Start.TButton", text="Verify & Continue", command=lambda: (on_select_defocus(), _create_rois()))
            self.structures_start_button.grid(row=0, column=3, padx=self.scale(5), pady=self.scale(5), sticky="e")
            Tooltip(widget=self.structures_start_button, header=self.structures_start_button["text"], text="This button starts the following process: \n - Update list based on user selections \n - For each active ROI: \n\t - Create the ROI if it does not exist \n\t - Execute ROI operators")
            ttk.Separator(self.structures_frame, orient="horizontal", style="InternalSeparator.TSeparator").grid(row=1, column=0, columnspan=4, padx=0, pady=0, sticky="ew")
            #Table header
            self.structures_header_enabled_label = ttk.Label(self.structures_frame, text="Enabled", style="ContentInteriorHeader.TLabel")
            self.structures_header_enabled_label.grid(row=2, column=0, padx=self.scale(5), pady=self.scale(5), sticky="ne")
            self.structures_header_name_label = ttk.Label(self.structures_frame, text="ROI Name", style="ContentInteriorHeader.TLabel")
            self.structures_header_name_label.grid(row=2, column=1, padx=self.scale(20), pady=self.scale(5), sticky="nw")
            self.structures_header_operator_label = ttk.Label(self.structures_frame, text="Operation", style="ContentInteriorHeader.TLabel")
            self.structures_header_operator_label.grid(row=2, column=2, padx=self.scale(5), pady=self.scale(5), sticky="nw")
            self.structures_header_state_label = ttk.Label(self.structures_frame, text="Comment", style="ContentInteriorHeader.TLabel")
            self.structures_header_state_label.grid(row=2, column=3, padx=self.scale(5), pady=self.scale(5), sticky="nw")
            Tooltip(widget=self.structures_header_state_label, 
                    text="Contoured = The ROI is already contoured, but may be recontoured\nExists = The ROI exists in the structureset, but is not drawn\nDefault disabled = The ROI operation is missing components or the structure is normaly not used", 
                    header="Comment explanations")
            self.progressbar.update(steps=2, step=1)
            
            #All operators of structures
            self.roi_geometry_dict = {}
            try:
                self.selected_plan = rs_case.TreatmentPlans[self.plan_name.get()]
                if not rs_examination: rs_examination = cc.get_current("Examination")
                
                for roi in self.selected_plan.BeamSets[0].DependentSubStructureSet.RoiStructures:
                    roi_name = roi.OfRoi.Name
                    roi_hascontours = roi.HasContours()
                    self.roi_geometry_dict[roi_name] = [roi.OfRoi, roi_hascontours]
            except:
                print("No plan selected")
                self.selected_plan = ""
                
            self.structures_BOX_operator_active = False
            #Prechecks
            ctvu_check = False if len(self.ctv_ctvu_rois) > 1 else True
            ctvu_check_label = "Union(CTV_*)" if ctvu_check else f"Union({self.ctv_ctvu_rois})"
            pcm_check = [] if not "PharynxConstr" in self.roi_names else ["PharynxConstr"]
            subtot_check = [s for s in self.roi_names if "SubmandGland_" in s]
            ictvpigtvp_check = False if not "CTV" in self.roi_names or not "IGTVp_95" in self.roi_names else True #Enluca
            
            
            
            #Special Structure setup
            structure_specs: dict[str, _StructureSpec] = {
                "BODY": _StructureSpec("BODY", "green", "External", operator=lambda: _remove_holes(onRoi="BODY"), operator_label="Remove holes in [BODY]"),
                "zzBOX": _StructureSpec("zzBOX", "lightgreen", "CTV", operator=lambda: _box_operator_structure(onRoi="zzBOX"), operator_label="Enable BOX operations"),
                "CTVu": _StructureSpec("CTVu", "pink", "CTV", operator=lambda: _structure_union(onRoi="CTVu", withRoi=self.ctv_ctvu_rois), operator_label=ctvu_check_label, should_create_override=ctvu_check),
                "zCTV_Left": _StructureSpec("zCTV_Left", "blue", "CTV", operator=lambda: _structure_union(onRoi="zCTV_Left", withRoi=["CTVu"], optional_BOX_operator=True), operator_label="Copy('CTVu') & BOX intersect"),
                "zCTV_Right": _StructureSpec("zCTV_Right", "yellow", "CTV", operator=lambda: _structure_union(onRoi="zCTV_Right", withRoi=["CTVu"], optional_BOX_operator=True), operator_label="Copy('CTVu') & BOX intersect"),
                "zCTV_Post": _StructureSpec("zCTV_Post", "orange", "CTV", operator=lambda: _structure_union(onRoi="zCTV_Post", withRoi=["CTVu"], optional_BOX_operator=True), operator_label="Copy('CTVu') & BOX intersect"),
                "zAvoid_Chin": _StructureSpec("zAvoid_Chin", "darkgreen", "Avoidance", operator=lambda: _structure_union(onRoi="zAvoid_Chin", withRoi=["BODY"], optional_BOX_operator=True), operator_label="Copy('BODY') & BOX intersect"),
                "zAvoid_Shoulder": _StructureSpec("zAvoid_Shoulder", "darkgreen", "Avoidance", operator=lambda: _structure_union(onRoi="zAvoid_Shoulder", withRoi=["BODY"], optional_BOX_operator=True), operator_label="Copy('BODY') & BOX intersect"),
                "zAvoid_Teeth": _StructureSpec("zAvoid_Teeth", "darkblue", "Avoidance", operator=None),
                "zArtefact": _StructureSpec("zArtefact", "darkblue", "Undefined", operator=None, should_create_override=True),
                "zCranioFix": _StructureSpec("zCranioFix", "pink", "Undefined", operator=None, should_create_override=True),
                "zImplant": _StructureSpec("zImplant", "pink", "Undefined", operator=None, should_create_override=True),
                "PCM_Sup": _StructureSpec("PCM_Sup", "pink", "Organ", operator=lambda: _structure_union(onRoi="PCM_Sup", withRoi=pcm_check), operator_label="Copy('PharynxConstr')", should_create_override=True if len(pcm_check) == 0 else False),
                "PCM_Mid": _StructureSpec("PCM_Mid", "purple", "Organ", operator=lambda: _structure_union(onRoi="PCM_Mid", withRoi=pcm_check), operator_label="Copy('PharynxConstr')", should_create_override=True if len(pcm_check) == 0 else False),
                "PCM_Inf": _StructureSpec("PCM_Inf", "magenta", "Organ", operator=lambda: _structure_union(onRoi="PCM_Inf", withRoi=pcm_check), operator_label="Copy('PharynxConstr')", should_create_override=True if len(pcm_check) == 0 else False),
                "Submandibular_Total":_StructureSpec("Submandibular_Total", "yellow", "Organ", operator=lambda: _structure_union(onRoi="Submandibular_Total", withRoi=subtot_check), operator_label=f"Union({subtot_check})", should_create_override=True if len(subtot_check) == 0 else False),
                
                #Enluca study
                "CTV-IGTVp": _StructureSpec("CTV-IGTVp", "pink", "CTV", operator=lambda: _crop_structure(onRoi="CTV-IGTVp", cropRoi=["CTV_66"], withRoi=["IGTVp_95"]), operator_label="Crop(CTV_66, IGTVp_95)", should_create_override=True if not ictvpigtvp_check else False),
                "zRing": _StructureSpec("zRing", "cyan", "Undefined", operator=lambda: _add_wall_on_structure(onRoi="zRing", fromRoi=["CTV_66"], margin_external=30, margin_internal=7), operator_label="Ring(CTV_66, 7 to 30mm)"),
                "IGTVu": _StructureSpec("IGTVu", "red", "GTV", operator=lambda: _structure_union(onRoi="IGTVu", withRoi=["IGTVp_95", "IGTVn_74", "IGTVn_66"]), operator_label="Union(IGTVp_95, IGTVn_74, IGTVn_66)"),
                "Lungs": _StructureSpec("Lungs", "purple", "Organ", operator=lambda: _structure_union(onRoi="Lungs", withRoi=["Lung_L", "Lung_R"]), operator_label="Union(Lung_L, Lung_R)"),
                "Lungs-IGTV": _StructureSpec("Lungs-IGTV", "purple", "Organ", operator=lambda: _crop_structure(onRoi="Lungs-IGTV", cropRoi=["Lungs"], withRoi=["IGTVu"]), operator_label="Crop(Lungs, IGTVu)"),
                "Skin": _StructureSpec("Skin", "pink", "Organ", operator=lambda: _add_wall_on_structure(onRoi="Skin", fromRoi=["BodySurface"], margin_external=0, margin_internal=-5), operator_label="Ring(BodySurface, -5 to 0mm)"),
                }
            
            #Rings
            try:
                ring_mid_name, ring_mid_sourse = f"zRing_{self.ctv_ctvu_dose[1]}", self.ctv_ctvu_rois[1]
                structure_specs[ring_mid_name] = _StructureSpec(
                    ring_mid_name, "cyan", "Undefined", operator=lambda: 
                        _add_wall_on_structure(onRoi=ring_mid_name, fromRoi=[ring_mid_sourse], margin_external=10, margin_internal=5)
                        , operator_label=f"Ring({ring_mid_sourse}, 5 to 10mm)"),
                structure_specs[ring_mid_name] = structure_specs[ring_mid_name][0]
                ring_low_name, ring_low_sourse = f"zRing_{self.ctv_ctvu_dose[2]}", self.ctv_ctvu_rois[2]
                structure_specs[ring_low_name] = _StructureSpec(
                    ring_low_name, "cyan", "Undefined", operator=lambda: 
                        _add_wall_on_structure(onRoi=ring_low_name, fromRoi=[ring_low_sourse], margin_external=15, margin_internal=5, crop_to_roi=[ring_mid_sourse], crop_to_roi_margin=10)
                        , operator_label=f"Crop(Ring({ring_low_sourse}, 5 to 15mm), {ring_mid_sourse}, 10mm)"),
                structure_specs[ring_low_name] = structure_specs[ring_low_name][0]
            except:
                pass
            
            self.plan = rs_case.TreatmentPlans[self.plan_name.get()]
            self.beamset = self.plan.BeamSets[0]
            active_specs = _get_structures_for_template(self.template_name.get(), structure_specs)
            
            _evaluate_structures(active_specs, self.roi_geometry_dict)
            
            #Populate table
            self.structure_vars = {}
            for row, spec in enumerate(active_specs.values()):
                reason_for_exclusion = ""
                if spec.should_create_reasoning[0] == "1":
                    if spec.should_create_reasoning[1] == "1":
                        reason_for_exclusion="Contoured"
                    else:
                        reason_for_exclusion="Exists"
                if spec.should_create_reasoning[2] == "1":
                    if reason_for_exclusion:
                        reason_for_exclusion+=""
                    else:
                        reason_for_exclusion="Default disabled"
                var = tk.BooleanVar(value=spec.should_create)
                self.structure_vars[spec.name] = var
                ttk.Checkbutton(self.structures_frame, variable=var, style="ContentInterior.TCheckbutton", command=on_checkbox_clicked).grid(row=row+3, column=0, sticky="e", padx=self.scale(5))
                ttk.Label(self.structures_frame, text=spec.name, style="ContentInterior.TLabel").grid(row=row+3, column=1, sticky="w", padx=self.scale(20))
                ttk.Label(self.structures_frame, text=spec.operator_label if spec.operator else "", style="ContentInterior.TLabel").grid(row=row+3, column=2, sticky="w", padx=self.scale(5))
                ttk.Label(self.structures_frame, text=reason_for_exclusion, style="ContentInterior.TLabel").grid(row=row+3, column=3, sticky="w", padx=self.scale(5))
            
            #Clean progressbar
            self.progressbar.update(steps=2, step=2)
            self.progressbar.clear()
            
        #Beams menu
        def beam_generation():
            self.progressbar.set_status("Opening window")
            self.progressbar.update(steps=2, step=0)
            
            #Remove focus on selection and update preview
            def _on_checkbox_clicked():
                self.beams_frame.focus_set()
                _update_backend_and_refresh()
                
            def _update_backend_and_refresh():
                _sync_gui_to_model()
                _refresh_beam_preview()
            
            #Update images
            def _refresh_beam_preview(preview_frame: tk.Frame = extra_frame):
                for widget in extra_frame.winfo_children():
                    widget.destroy()
                template_name = self.template_name.get()
                if template_name not in self.template_beams_figure:
                    return
                structure_data = self.template_beams_figure[template_name]
                bodys1 = structure_data["bodys1"]
                targets1 = structure_data["targets1"]
                others1 = structure_data["others1"]
                bodys2 = structure_data["bodys2"]
                targets2 = structure_data["targets2"]
                others2 = structure_data["others2"]
                bodys3 = structure_data["bodys3"]
                targets3 = structure_data["targets3"]
                others3 = structure_data["others3"]
                
                active_angles = [[beam["G"], beam["C"]] for beam in self.beam_table if beam["enabled"]]
                create_patient_views(parent=extra_frame, scale_function=self.scale, bodys1=bodys1, targets1=targets1, others1=others1, 
                                     bodys2=bodys2, targets2=targets2, others2=others2,
                                     bodys3=bodys3, targets3=targets3, others3=others3,angles=active_angles)
            
            #Update backend based on selections
            def _sync_gui_to_model():
                for name, var in self.beam_vars.items():
                    self.beam_table[name]["enabled"] = var.get()
            
            #Assists in determining beam order
            def _angular_sort_key(g: float, direction: str) -> float:
                half = 0 if g <= 180.0 else 1 #0 for [0, 180], 1 for (180, 360)
                if direction == "CCW":
                    if half == 0:
                        return (0, -g) # 180 down to 0
                    else:
                        return (1, -g) # 359.9 down to 180.1
                else:  # CW
                    if half == 1:
                        return (0, g) # 180.1 up to 359.9
                    else:
                        return (1, g) # 0 up to 180
            
            #Assist in ordering for gantry and couch angles
            def _beam_sort_key(beam: dict, direction: str):
                c = beam["C"]
                g = beam["G"]
                
                if c != 0:
                    # Couch beams last, always ascending by C
                    return (1, c, g)
                else:
                    return (0, *_angular_sort_key(g, direction))
            
            #Convert template list to sorted table
            def _parse_and_order_beams(items: List[str]) -> List[Dict]:
                beam_pattern = re.compile(r"G([\d.]+)\s+C([\d.]+)(?:\s+R(\d+))?(?:\s+A(\d+))?")
                #beam_pattern = re.compile(r"G([\d.]+)\s+C([\d.]+)\s+R(\d+)")
                beams = []
                for raw in items[1:]:
                    enabled = not raw.startswith("*")
                    clean_string = raw.lstrip("*")
                    
                    match = beam_pattern.search(clean_string)
                    g = float(match.group(1))
                    c = float(match.group(2))
                    r = int(match.group(3)) if match.group(3) is not None else ""
                    a = int(match.group(4)) if match.group(4) is not None else None
                        
                    beams.append({"G": g,"C": c,"R": r,"enabled": enabled,"airgap":a})
                    
                beams.sort(key=lambda b: _beam_sort_key(b, self.beam_direction.get()))
                return beams
            
            #Determine best isocenter structure
            def _find_priority_ctv(items: List[str]) -> str:
                # Compile patterns in priority order
                priority_patterns = [
                    re.compile(r"^CTVu$"),          # Highest priority
                    re.compile(r"^CTV$"),           # Exact CTV
                    re.compile(r".*CTV$"),           # CTV with prefix
                    re.compile(r"^CTV_\d+$"),       # CTV_##
                ]
                for pattern in priority_patterns:
                    for item in items:
                        if pattern.match(item):
                            return item
                return ""
            
            #Automatic formating of beam name to standard naming protocol
            def _format_beam_string(beam_number: int, beam: dict) -> str:
                parts = []
                parts.append(f"{beam_number:02d}") # Beam number (always, two digits)
                parts.append(_format_degrees(beam["G"])) # Gantry angle
                if beam["C"] != 0: # Couch angle (only if non-zero)
                    parts.append(f"< {_format_degrees(beam['C'])}")
                if beam["R"] != 0 and beam["R"] != "": # RS (only if non-zero)
                    parts.append(f"RS{beam['R']}")
                return " ".join(parts)
            
            #Helper function for automatic formating above
            def _format_degrees(value: float) -> str:
                if value.is_integer():
                    return f"{int(value)}"
                else:
                    return f"{value:.1f}" #if not int, then at most one decimal
            
            #Helper for beam angle match tolerance
            def _gantry_matches(g: float, candidates: list[float], tol: float = 0.1) -> bool:
                return any(abs(g - c) <= tol for c in candidates)
            
            #Applies avoid structures to beam
            def _apply_beam_avoid_structures(plan, beam: dict, beam_number: int, tol: float = 0.1):
                print(beam_number, beam)
                template_name = self.template_name.get()
                
                # Check if any template is available
                active_avoid_template = ""
                for key in self.template_beams_avoid.keys():
                    if key in template_name:
                        active_avoid_template = key
                        
                if not active_avoid_template: 
                    return
                
                avoid_definitions = self.template_beams_avoid[active_avoid_template]
                gantry = beam["G"]
                
                roi_names_to_apply = []
                for roi_name, gantry_list in avoid_definitions.items():
                    # Check ROI exists in case
                    if roi_name not in self.roi_names:
                        continue
                    # Check gantry angle match (with tolerance)
                    if _gantry_matches(gantry, gantry_list, tol):
                        roi_names_to_apply.append(roi_name)
                        
                # Apply avoids if any matched
                if roi_names_to_apply:
                    plan.PlanOptimizations[0].OptimizationParameters.TreatmentSetupSettings[0].BeamSettings[beam_number-1].SetOarRangeMarginRois(RoiNames=roi_names_to_apply)
                    
            #Replaces existing beams with enabled beams
            def _place_beams():
                table_length = sum(1 for beam in self.beam_table if beam["enabled"])
                self.progressbar.set_status("Creating beams")
                self.progressbar.update(steps=table_length+1, step=1)
                self.beam_table.sort(key=lambda b: _beam_sort_key(b, self.beam_direction.get()))
                plan = rs_case.TreatmentPlans[self.plan_name.get()]
                beamset = plan.BeamSets[0]
                if len(beamset.Beams) > 0:
                    answer = messagebox.askokcancel("askokcancel", "There are existing beams in the plan.\n These will be deleted!\n\n Continue?")
                    if not answer:
                        return
                    beamset.ClearBeams(RemoveBeams=True, ClearBeamModifiers=True, BeamNames=[]) #Clear existing beams
                
                beam_number=0
                #isocenter_position = beamset.DependentSubStructureSet.RoiStructures[self.beams_isocenter_variable.get()].GetCenterOfRoi()
                isocenter_position = _get_center_of_roi(beamset, self.beams_isocenter_variable.get())
                isocenter_position_resulution = 1 # Set to 1, 0.5, 0.1, 0.01 etc
                isocenter_position = {k: round(v / isocenter_position_resulution) * isocenter_position_resulution for k, v in isocenter_position.items()} #Round isocenter position to required resolution
                isocenter_name = plan.Name + "iso"
                with cc.CompositeAction('Script: Add beams'):
                    for beam in self.beam_table:
                        if beam["enabled"]:
                            if self.beams_rangshifter_override.get() != "": #If range shifter is being overwritten
                                beam['R'] = self.beams_rangshifter_override.get() if self.beams_rangshifter_override.get() != "None" else ""
                            if self.beams_AirGap_override.get() != "": #If air gap is being overwritten
                                beam['airgap'] = self.beams_AirGap_override.get() if self.beams_AirGap_override.get() != "Retract" else None
                            
                            if beam['airgap'] == "": beam['airgap'] = None #Backup
                            if beam['R'] == "" or 0: beam['airgap'] = None #Backup
                            if beam['R'] == 0: beam['R'] = "" #Backup
                            
                            beam_number+=1
                            match raystation_version:
                                case "2024":
                                    beamset.CreatePBSIonBeam(ArcRotationDirection="None", 
                                                             ArcStopGantryAngle=None, 
                                                             SnoutId="S1", 
                                                             SpotTuneId="4.0", 
                                                             RangeShifter=f"RS = {str(beam['R'])} cm" if not beam['R'] == "" else None, 
                                                             MinimumAirGap=beam["airgap"], #5
                                                             MetersetRateSetting="", 
                                                             IsocenterData={ 'Position': isocenter_position, 'NameOfIsocenterToRef': "" if beam_number==0 else isocenter_name, 'Name': isocenter_name, 'Color': "98, 184, 234" }, 
                                                             Name=_format_beam_string(beam_number=beam_number, beam=beam), 
                                                             Description="", 
                                                             GantryAngle=beam["G"], 
                                                             CouchRotationAngle=beam["C"], 
                                                             CouchPitchAngle=0, 
                                                             CouchRollAngle=0, 
                                                             CollimatorAngle=0)
                                case "2025":
                                    beamset.CreatePBSIonBeam(ArcRotationDirection="None", 
                                                             ArcStopGantryAngle=None, 
                                                             SnoutId="S1", 
                                                             RangeShifter=f"RS = {str(beam['R'])} cm" if not beam['R'] == "" else None, 
                                                             MinimumAirGap=beam["airgap"], #5
                                                             MetersetRateSetting="", 
                                                             IsocenterData={ 'Position': isocenter_position, 'NameOfIsocenterToRef': "" if beam_number==0 else isocenter_name, 'Name': isocenter_name, 'Color': "98, 184, 234" }, 
                                                             Name=_format_beam_string(beam_number=beam_number, beam=beam), 
                                                             Description="", 
                                                             GantryAngle=beam["G"], 
                                                             CouchRotationAngle=beam["C"], 
                                                             CouchPitchAngle=0, 
                                                             CouchRollAngle=0, 
                                                             CollimatorAngle=0)
                            
                            _apply_beam_avoid_structures(plan=plan, beam=beam, beam_number=beam_number)
                            self.progressbar.update(steps=table_length+1, step=beam_number+1)
                self.progressbar.set_status("")
                self.progressbar.clear()
            
            #Cleanup
            for widget in list(self.template_content_frame.winfo_children())+list(extra_frame.winfo_children()):
                widget.destroy()
            #Frames
            self.beams_frame = tk.Frame(self.template_content_frame, bg=colors.contentinterior_background)
            self.beams_frame.grid(row=0, column=0, sticky="nsew")
            self.beams_frame.columnconfigure(0, weight=1)
            self.beams_table_frame = tk.Frame(self.beams_frame, bg=colors.contentinterior_background)
            self.beams_table_frame.grid(row=2, column=0, sticky="nw", padx=(self.scale(200),0))
            self.beams_table_frame.columnconfigure(0, weight=0) #Enabled
            self.beams_table_frame.columnconfigure(1, weight=0) #Content
            self.beams_table_frame.columnconfigure(2, weight=0) #Content
            self.beams_table_frame.columnconfigure(3, weight=0) #Content
            self.beams_table_frame.columnconfigure(4, weight=0) #Content
            self.beams_add_frame = tk.Frame(self.beams_frame, bg=colors.contentinterior_background)
            self.beams_add_frame.grid(row=3, column=0, sticky="nw", padx=(self.scale(200),0))
            self.beams_add_frame.columnconfigure(0, weight=0) #Enabled (skipped)
            self.beams_add_frame.columnconfigure(1, weight=0) #Content
            self.beams_add_frame.columnconfigure(2, weight=0) #Content
            self.beams_add_frame.columnconfigure(3, weight=0) #Content
            self.beams_add_frame.columnconfigure(4, weight=0) #Content
            self.beams_add_frame.columnconfigure(5, weight=0) #Button
            self.beams_settings_frame = tk.Frame(self.beams_frame, bg=colors.contentinterior_background)
            self.beams_settings_frame.grid(row=7, column=0, sticky="nw", padx=(self.scale(200),0))
            self.beams_settings_frame.columnconfigure(0, weight=0) #Enabled
            self.beams_settings_frame.columnconfigure(1, weight=0) #Content
            #Title
            ttk.Label(self.beams_frame, text="Beams", style="HeaderInterior.TLabel").grid(row=0, column=0, padx=self.scale(5), pady=self.scale(5), sticky="nw")
            self.beams_start_button = ttk.Button(self.beams_frame, style="Start.TButton", text="Verify & Continue", command=lambda: (on_select_defocus(), _place_beams()))
            self.beams_start_button.grid(row=0, column=0, padx=self.scale(5), pady=self.scale(5), sticky="ne")
            Tooltip(widget=self.beams_start_button, header=self.beams_start_button["text"], text="This button starts the following process: \n - Update list based on user selections \n - Adds each beam with name in order")
            ttk.Separator(self.beams_frame, orient="horizontal", style="InternalSeparator.TSeparator").grid(row=1, column=0, padx=0, pady=0, sticky="ew")
            #Table header
            ttk.Label(self.beams_table_frame, text="Enabled", style="ContentInteriorHeader.TLabel").grid(row=0, column=0, padx=self.scale(5), pady=self.scale(5), sticky="ne")
            ttk.Label(self.beams_table_frame, text="Gantry angle", style="ContentInteriorHeader.TLabel").grid(row=0, column=1, padx=self.scale(5), pady=self.scale(5), sticky="nw")
            ttk.Label(self.beams_table_frame, text="Couch angle", style="ContentInteriorHeader.TLabel").grid(row=0, column=2, padx=self.scale(5), pady=self.scale(5), sticky="nw")
            ttk.Label(self.beams_table_frame, text="Range shifter", style="ContentInteriorHeader.TLabel").grid(row=0, column=3, padx=self.scale(5), pady=self.scale(5), sticky="nw")
            ttk.Label(self.beams_table_frame, text="Air gap", style="ContentInteriorHeader.TLabel").grid(row=0, column=4, padx=self.scale(5), pady=self.scale(5), sticky="nw")
            self.progressbar.update(steps=2, step=1)
            #Resize adder frame to table frame
            self.beams_table_frame.update_idletasks()
            widths = []
            for col in range(5):
                bbox = self.beams_table_frame.grid_bbox(column=col, row=0)
                widths.append(bbox[2])  # width
            for col, w in enumerate(widths):
                self.beams_add_frame.grid_columnconfigure(col, minsize=w)
            #Get beams
            data = self.template_beams[self.template_name.get()]
            self.beam_direction = tk.Variable()
            self.beam_direction.set(data[0].upper())
            self.beam_table = _parse_and_order_beams(data)
            #Populate table in frame
            table_row_offset = 1
            self.beams_current_row = table_row_offset
            self.beam_vars = {}
            for row_index, beam in enumerate(self.beam_table):
                enabled = beam["enabled"]
                gantry = beam["G"]
                couch = beam["C"]
                rs = beam["R"]
                airgap = beam["airgap"]
                
                var = tk.BooleanVar(value=enabled)
                self.beam_vars[row_index] = var
                ttk.Checkbutton(self.beams_table_frame, variable=var, style="ContentInterior.TCheckbutton", command=_on_checkbox_clicked).grid(row=self.beams_current_row, column=0, sticky="e", padx=self.scale(20))
                ttk.Label(self.beams_table_frame, text=gantry, style="ContentInterior.TLabel").grid(row=self.beams_current_row, column=1, sticky="w", padx=self.scale(5))
                ttk.Label(self.beams_table_frame, text=couch, style="ContentInterior.TLabel").grid(row=self.beams_current_row, column=2, sticky="w", padx=self.scale(5))
                ttk.Label(self.beams_table_frame, text=rs, style="ContentInterior.TLabel").grid(row=self.beams_current_row, column=3, sticky="w", padx=self.scale(5))
                ttk.Label(self.beams_table_frame, text=airgap, style="ContentInterior.TLabel").grid(row=self.beams_current_row, column=4, sticky="w", padx=self.scale(5))
                
                self.beams_current_row += 1
                if row_index < len(self.beam_table) -1:
                    ttk.Separator(self.beams_table_frame, orient="horizontal", style="Table.TSeparator").grid(row=self.beams_current_row, column=0, columnspan=5, sticky="ew")
                    self.beams_current_row += 1
            #add frame - for adding additional non-standard beams
            ttk.Label(self.beams_add_frame, text="New", style="ContentInteriorHeader.TLabel").grid(row=0, column=0, padx=self.scale(5), sticky="e")
            self.beams_add_gantry_variable = tk.Variable()
            self.beams_add_gantry_entry = ttk.Entry(self.beams_add_frame, textvariable=self.beams_add_gantry_variable, style="Entry1.TEntry", width=self.scale(10))
            self.beams_add_gantry_entry.grid(row=0, column=1, padx=self.scale(5), sticky="w")
            Tooltip(widget=self.beams_add_gantry_entry, header="Gantry", text="The custom beam will have this gantry angle.\nValid angles are between 0 - 359.9°.")
            self.beams_add_couch_variable = tk.Variable()
            self.beams_add_couch_entry = ttk.Entry(self.beams_add_frame, textvariable=self.beams_add_couch_variable, style="Entry1.TEntry", width=self.scale(10))
            self.beams_add_couch_entry.grid(row=0, column=2, padx=self.scale(5), sticky="w")
            Tooltip(widget=self.beams_add_couch_entry, header="Couch", text="The custom beam will have this couch angle.\nValid angles are between 0 - 100 and 260 - 359.9°.")
            self.beams_add_rs_variable = tk.Variable()
            self.beams_add_rs_entry = ttk.Entry(self.beams_add_frame, textvariable=self.beams_add_rs_variable, style="Entry1.TEntry", width=self.scale(10))
            self.beams_add_rs_entry.grid(row=0, column=3, padx=self.scale(5), sticky="w")
            Tooltip(widget=self.beams_add_rs_entry, header="Range shifter", text="The custom beam will have this range shifter.\nValid range shifters are [2, 3, 5].\nIf the input is empty, there is no range shifter.")
            self.beams_add_rs_variable.set(self.beam_table[0]["R"])
            self.beams_add_airgap_variable = tk.Variable()
            self.beams_add_airgap_entry = ttk.Entry(self.beams_add_frame, textvariable=self.beams_add_airgap_variable, style="Entry1.TEntry", width=self.scale(10))
            self.beams_add_airgap_entry.grid(row=0, column=4, padx=self.scale(5), sticky="w")
            Tooltip(widget=self.beams_add_airgap_entry, header="Air gap", text="The custom beam will have this airgap.\nValid air gaps are between 2 - 15cm.\nIf the input is empty, the snout will be retracted.")
            airgap = self.beam_table[0].get("airgap","")
            self.beams_add_airgap_variable.set(airgap if not airgap is None else "")
            self.beams_add_button = ttk.Button(self.beams_add_frame, style="Start.TButton", text="Add beam", command=lambda: (on_select_defocus(), _add_custom_beam()))
            self.beams_add_button.grid(row=0, column=5, padx=self.scale(5), sticky="ne")
            Tooltip(widget=self.beams_add_button, header=self.beams_add_button["text"], text="This button starts the following process: \n - Check validity of inputs \n - Adds beam to beam table")
            #This function adds custom beams if all inputs are valid.
            def _add_custom_beam():
                gantry = str(self.beams_add_gantry_variable.get()).replace(",", ".")
                couch = str(self.beams_add_couch_variable.get()).replace(",", ".")
                if not _is_valid_angle(gantry):
                    messagebox.showerror("Bad input","The gantry angle is not valid. \nPlease provide a valid number betwwen 0.0 - 359.9.\nPlease check that you are using [.] and not [,].")
                    return
                if not _is_valid_angle(couch) or 100 < float(couch) < 260:
                    messagebox.showerror("Bad input","The couch angle is not valid. \nPlease provide a valid number betwwen 0.0 - 100.0 or 260.0 - 359.9.\nPlease check that you are using [.] and not [,].")
                    return
                if not str(self.beams_add_rs_variable.get()) in ["", "2", "3", "5"]:
                    messagebox.showerror("Bad input","The range shifter is not valid. \nPlease provide a valid range shifter of 2, 3 or 5. \nIf you do not want a range shifter, leave the input completely empty.")
                    return
                if not _is_valid_value(self.beams_add_airgap_variable.get()):
                    messagebox.showerror("Bad input","The air gap is not valid. \nPlease provide a valid air gap between 2 - 15. \nIf you want full retraction, leave the input completely empty.")
                    return
                gantry_val = float(gantry)
                couch_val = float(couch)
                rs_val = self.beams_add_rs_variable.get()
                rs_val = int(rs_val) if rs_val != "" else ""
                airgap_raw = self.beams_add_airgap_variable.get()
                airgap_val = int(airgap_raw) if airgap_raw != "" else ""
                if rs_val == "": airgap_val = ""
                
                new_beam = {"G": gantry_val,"C": couch_val,"R": rs_val,"enabled": True,"airgap": airgap_val}
                self.beam_table.append(new_beam)
                
                row_index = len(self.beam_table) - 1
                var = tk.BooleanVar(value=True)
                self.beam_vars[row_index] = var
                
                self.beams_current_row += 1
                ttk.Separator(self.beams_table_frame,orient="horizontal",style="Table.TSeparator").grid(row=self.beams_current_row - 1,column=0,columnspan=5,sticky="ew")
                ttk.Checkbutton(self.beams_table_frame,variable=var,style="ContentInterior.TCheckbutton",command=_on_checkbox_clicked).grid(row=self.beams_current_row, column=0, sticky="e", padx=self.scale(20))
                ttk.Label(self.beams_table_frame, text=gantry_val, style="ContentInterior.TLabel").grid(row=self.beams_current_row, column=1, sticky="w", padx=self.scale(5))
                ttk.Label(self.beams_table_frame, text=couch_val, style="ContentInterior.TLabel").grid(row=self.beams_current_row, column=2, sticky="w", padx=self.scale(5))
                ttk.Label(self.beams_table_frame, text=rs_val, style="ContentInterior.TLabel").grid(row=self.beams_current_row, column=3, sticky="w", padx=self.scale(5))
                ttk.Label(self.beams_table_frame, text=airgap_val, style="ContentInterior.TLabel").grid(row=self.beams_current_row, column=4, sticky="w", padx=self.scale(5))
                self.beams_current_row += 1
                
                self.beams_add_gantry_variable.set("")
                self.beams_add_couch_variable.set("")
                _refresh_beam_preview()
                
            #Both function below are helper functions to the above function (_add_custom_beam).
            def _is_valid_angle(x: str) -> bool:
                try:
                    return 0.0 <= float(x) <= 359.9
                except:
                    return False
            def _is_valid_value(x: str) -> bool:
                if x == "":
                    return True
                try:
                    return 2 <= float(x) <= 15
                except ValueError:
                    return False
            
            #settings
            ttk.Separator(self.beams_frame, orient="horizontal", style="InternalSeparator.TSeparator").grid(row=4, column=0, padx=0, pady=0, sticky="ew")
            self.beams_label2 = ttk.Label(self.beams_frame, text="Settings", style="HeaderInterior.TLabel")
            self.beams_label2.grid(row=5, column=0, padx=self.scale(5), pady=self.scale(5), sticky="nw")
            ttk.Separator(self.beams_frame, orient="horizontal", style="InternalSeparator.TSeparator").grid(row=6, column=0, padx=0, pady=0, sticky="ew")
            #Isocenter
            self.ctv_roi_names = []
            self.roi_names = []
            for roi in rs_case.PatientModel.RegionsOfInterest: #Check for roi updates
                if roi.Type == "Ctv" and "ctv" in roi.Name.lower():
                    self.ctv_roi_names.append(roi.Name)
                self.roi_names.append(roi.Name)
            self.roi_names.sort()
            self.beams_isocenter_label = ttk.Label(self.beams_settings_frame, text="Isocenter", style="ContentInterior.TLabel")
            self.beams_isocenter_label.grid(row=0, column=0, padx=self.scale(5), pady=self.scale(5), sticky="ne")
            self.beams_isocenter_variable = tk.Variable()
            self.beams_isocenter_combobox = ttk.Combobox(self.beams_settings_frame, style="ComboboxInterior.TCombobox", textvariable=self.beams_isocenter_variable, values=self.roi_names, width=self.scale(20), state="readonly")
            self.beams_isocenter_combobox.configure(font=settings.combointerior_font)
            self.beams_isocenter_combobox.grid(row=0, column=1, padx=self.scale(5), pady=self.scale(5), sticky="nw")
            self.beams_isocenter_combobox.bind("<<ComboboxSelected>>", on_select_defocus)
            self.beams_isocenter_variable.set(_find_priority_ctv(self.ctv_roi_names))
            Tooltip(widget=self.beams_isocenter_label, header=self.beams_isocenter_label["text"], text="Beams isocenter will be located\nat the center of the selected roi", delay=0)
            #Beam direction override
            self.beams_direction_override_label = ttk.Label(self.beams_settings_frame, text="Beam order override", style="ContentInterior.TLabel")
            self.beams_direction_override_label.grid(row=1, column=0, padx=self.scale(5), pady=self.scale(5), sticky="ne")
            self.beams_direction_override_combobox = ttk.Combobox(self.beams_settings_frame, style="ComboboxInterior.TCombobox", textvariable=self.beam_direction, values=["CCW","CW"], width=self.scale(20), state="readonly")
            self.beams_direction_override_combobox.configure(font=settings.combointerior_font)
            self.beams_direction_override_combobox.grid(row=1, column=1, padx=self.scale(5), pady=self.scale(5), sticky="nw")
            self.beams_direction_override_combobox.bind("<<ComboboxSelected>>", on_select_defocus)
            Tooltip(widget=self.beams_direction_override_combobox, header=self.beams_direction_override_label["text"], text="This combobox specifies the beam order of enabled beams.\nNon-couch rotation beams are placed first.", delay=0)
            #RangeShifter override
            self.beams_rangshifter_override_label = ttk.Label(self.beams_settings_frame, text="Range shifter override", style="ContentInterior.TLabel")
            self.beams_rangshifter_override_label.grid(row=2, column=0, padx=self.scale(5), pady=self.scale(5), sticky="ne")
            self.beams_rangshifter_override = tk.Variable()
            self.beams_rangshifter_override_combobox = ttk.Combobox(self.beams_settings_frame, style="ComboboxInterior.TCombobox", textvariable=self.beams_rangshifter_override, values=["","None",2,3,5], width=self.scale(20), state="readonly")
            self.beams_rangshifter_override_combobox.configure(font=settings.combointerior_font)
            self.beams_rangshifter_override_combobox.grid(row=2, column=1, padx=self.scale(5), pady=self.scale(5), sticky="nw")
            self.beams_rangshifter_override_combobox.bind("<<ComboboxSelected>>", on_select_defocus)
            Tooltip(widget=self.beams_rangshifter_override_combobox, header=self.beams_rangshifter_override_label["text"], text="If this combobox has a value it will override \nany range shifter in the table above", delay=0)
            #AirGap override
            self.beams_AirGap_override_label = ttk.Label(self.beams_settings_frame, text="Air gap override", style="ContentInterior.TLabel")
            self.beams_AirGap_override_label.grid(row=3, column=0, padx=self.scale(5), pady=self.scale(5), sticky="ne")
            self.beams_AirGap_override = tk.Variable()
            self.beams_AirGap_override_combobox = ttk.Combobox(self.beams_settings_frame, style="ComboboxInterior.TCombobox", textvariable=self.beams_AirGap_override, values=["",2,3,4,5,6,7,8,9,10,11,12,13,14,15,"Retract"], width=self.scale(20), state="readonly")
            self.beams_AirGap_override_combobox.configure(font=settings.combointerior_font)
            self.beams_AirGap_override_combobox.grid(row=3, column=1, padx=self.scale(5), pady=self.scale(5), sticky="nw")
            self.beams_AirGap_override_combobox.bind("<<ComboboxSelected>>", on_select_defocus)
            Tooltip(widget=self.beams_AirGap_override_combobox, header=self.beams_AirGap_override_label["text"], text="If this combobox has a value it will override \nany air gap in the table above", delay=0)
            
            #Create preview images
            _refresh_beam_preview()
            
            self.progressbar.update(steps=2, step=2)
            self.progressbar.set_status("")
            self.progressbar.clear()
            
        #Optimization menu
        def optimization():
            #Remove focus on selection
            def _on_checkbox_clicked():
                self.optimization_frame.focus_set()
            def on_select_defocus(event = None):
                if not event == None:
                    event.widget.selection_clear()
                else:
                    self.template_main_frame.focus_set()
            #Return user updates to backend
            def _sync_objectives_gui_to_model(objective_list: dict, objective_variables: dict):
                for row_index, obj in objective_list.items():
                    variables = objective_variables[row_index]
            
                    obj["enabled"] = variables["enabled"].get()
                    obj["match_roi_name"] = variables["match_roi"].get()
            #Convert relative doses to absolute dose if applicable
            def _convert_dose(dose: int | float | str):
                if isinstance(dose, (int, float)):
                    return dose
                else:
                    try:
                        return float(dose)
                    except ValueError: #If string contains %
                        return float(dose[:-1])*self.beam_set.Prescription.PrimaryPrescriptionDoseReference.DoseValue/10000
                
            #Checks which template matched the selected template
            def _resolve_template_key(selected_template: str, template_dict: dict[str, list[str]]):
                if template_dict.get(selected_template):
                    return selected_template
                for template_key in template_dict:
                    if template_key in selected_template:
                        return template_key
                return None
            def _select_ptv(ptvs, mode):
                if not ptvs: return None
                if mode == "HIGHEST":
                    return ptvs[-1]
                if mode == "LOWEST":
                    return ptvs[0]
                if mode == "MID":
                    return ptvs[len(ptvs)//2] if len(ptvs) > 1 else ptvs[0]
            #Returns PTVs sorted by prescription dose
            def _get_sorted_ptvs() -> list[tuple[str, float]]:
                ptv_pattern = re.compile(r"PTV(?:_(\d+))?")
                ptvs = []
                for roi in self.roi_names:
                    m = ptv_pattern.fullmatch(roi)
                    if not m:
                        continue
                    dose = float(m.group(1)) if m.group(1) else (self.beam_set.Prescription.PrimaryPrescriptionDoseReference.DoseValue/100)
                    ptvs.append((roi, dose))
                return sorted(ptvs, key=lambda x: x[1])
            #Converts relative dose to absolute dose in objectives
            def _scale_dose_param(parameters: dict, target_dose: float):
                if "dose" not in parameters: return
                dose = parameters["dose"]
                if isinstance(dose, str) and dose.endswith("%prescr"):
                    pct = float(dose.rstrip("%prescr")) / 100
                    try:
                        parameters["dose"] = round(pct * self.beam_set.Prescription.PrimaryPrescriptionDoseReference.DoseValue/100, 2)
                    except AttributeError:
                        messagebox.showerror("Error", "No normalization dose found! \nMissing prescription dose?")
                        raise
                elif isinstance(dose, str) and dose.endswith("%"):
                    pct = float(dose.rstrip("%")) / 100
                    parameters["dose"] = round(pct * target_dose, 2)
                else:
                    parameters["dose"] = float(dose)
            #Finds abvailable beams in valid beam range, and applies beam names
            def _resolve_beam_list(beam_list, tol=0.5):
                resolved = []
                try:
                    lower, upper = min(beam_list), max(beam_list)
                except ValueError:
                    messagebox.showerror("Error", "No beams found! \nCan not continue without beams!")
                    raise
                for b in beam_list:
                    # Already a beam name
                    if isinstance(b, str):
                        resolved.append(b)
                        continue
                    
                    # Numeric -> gantry angle lookup
                    if isinstance(b, (int, float)):
                        for beam in self.beam_set.Beams:
                            if beam.Name in resolved: continue
                            if beam.CouchRotationAngle != 0: continue
                            if lower - tol < beam.GantryAngle < upper + tol:
                                resolved.append(beam.Name)
                return resolved
            # Lowercase and remove unwanted characters
            def _normalize(name: str) -> str: 
                return name.lower().replace("_", "").replace(" ", "")
            #Parses and builds the list of targets (CTV, PTV, zCTV...) to handle
            def _build_active_rois():
                selected_template = self.template_name.get()
                target_template_key = _resolve_template_key(selected_template, self.template_target_templates)
                oar_template_key = _resolve_template_key(selected_template, self.template_oar_templates)
                
                parsed_target_criteria = {}
                study = self._resolve_closest_template_name(self.template_name.get(), self.study_parameters.target_objectives)
                if study:
                    target_criteria = self.study_parameters.target_objectives[study]
                    template_targets = set(self.study_parameters.target_objectives[study].keys())
                else:
                    target_criteria = self.template_target_criteria
                    template_targets = set(self.template_target_templates[target_template_key])
                    print(template_targets)
                for roi_key, objectives in target_criteria.items():
                    # SCRIPT-based targets
                    if roi_key.startswith("SCRIPT_"):
                        if roi_key not in template_targets:
                            continue

                        match roi_key:
                            case "SCRIPT_CTV":
                                #Match: "CTV", "CTV_70", etc.
                                ctv_pattern = re.compile(r".*CTV(?:_(\d+))?$") #(r"^CTV(?:_(\d+))?$")
                                
                                for roi_name in self.roi_names:
                                    if roi_name not in self.roi_geometry_dict:
                                        continue
                                    if not self.roi_geometry_dict[roi_name][2] in ("Ctv", "Ptv", "Gtv", "Itv", "TreatedVolume", "IrradiatedVolume"): #Check if target
                                        continue
                                    if not self.roi_geometry_dict[roi_name][1]: #Check if contoured
                                        continue
                                    m = ctv_pattern.match(roi_name)
                                    if not m: continue
                                    obj_copy = deepcopy(objectives)
                                    
                                    #Dose handling
                                    for obj_type, params in obj_copy.items():
                                        if params.get("dose") == "100%":
                                            if m.group(1) is None:
                                                # CTV -> 100% of prescription
                                                params["dose"] = float(self.beam_set.Prescription.PrimaryPrescriptionDoseReference.DoseValue/100)
                                            else:
                                                #CTV_## -> ## is prescription dose, adjusted to closest 0.01 Gy/fraction (e.g. CTV_50 -> dose=49.98)
                                                params["dose"] = self.beam_set.FractionationPattern.NumberOfFractions*round(float(m.group(1))/self.beam_set.FractionationPattern.NumberOfFractions*100,0)/100
                                                
                                    parsed_target_criteria[roi_name] = obj_copy
                                    
                            case "SCRIPT_PTV_HIGHEST":
                                # Expected patterns: "PTV", "PTV_70", etc.
                                ptv_pattern = re.compile(r"PTV(?:_(\d+))?")
                                
                                ptv_candidates: list[tuple[str, float]] = []
                                
                                for roi_name in self.roi_names:
                                    m = ptv_pattern.fullmatch(roi_name)
                                    if not m: continue
                                    dose = 0.0 if m.group(1) is None else float(m.group(1))
                                    ptv_candidates.append((roi_name, dose))
                                    
                                if not ptv_candidates: continue  # No valid PTVs found → skip
                                
                                # Select PTV with highest ## dose, fallback to plain PTV if only one exists
                                best_roi, best_dose = max(ptv_candidates, key=lambda x: x[1])
                                
                                obj_copy = deepcopy(objectives)
                                    
                                for obj_type, params in obj_copy.items():
                                    if params.get("dose") == "100%":
                                        if best_dose == 0.0:
                                            # PTV → 100% of prescription
                                            params["dose"] = float(self.beam_set.Prescription.PrimaryPrescriptionDoseReference.DoseValue/100)
                                        else:
                                            # PTV_## → ## is prescription dose, adjusted to closest 0.01 Gy/fraction (e.g. CTV_50 -> dose=49.98)
                                            params["dose"] = (self.beam_set.FractionationPattern.NumberOfFractions*round(float(m.group(1))/self.beam_set.FractionationPattern.NumberOfFractions*100,0)/100)
                                            
                                parsed_target_criteria[best_roi] = obj_copy
                            case "SCRIPT_zPTV!_MID":
                                roi_candidates = ["zPTV!_mid", "zPTV!_intermediate"]
                                matched_roi = next((roi for roi in self.roi_names if roi in roi_candidates),None)
                                if not matched_roi: continue
                            
                                ptvs = _get_sorted_ptvs()
                                if not ptvs: continue
                            
                                # Middle PTV (fallback to lowest if only one exists)
                                if len(ptvs) > 1:
                                    _, target_dose = ptvs[len(ptvs) // 2]
                                else:
                                    _, target_dose = ptvs[0]
                            
                                obj_copy = deepcopy(objectives)
                            
                                for obj_type, params in obj_copy.items():
                                    _scale_dose_param(params, target_dose)
                            
                                parsed_target_criteria[matched_roi] = obj_copy
                            case "SCRIPT_zPTV!_LOWEST":
                                roi_candidates = ["zPTV!_low", "zPTV!_lower"]
                                matched_roi = next((roi for roi in self.roi_names if roi in roi_candidates),None)
                                if not matched_roi: continue
                            
                                ptvs = _get_sorted_ptvs()
                                if not ptvs:continue
                            
                                # Lowest-dose PTV
                                _, target_dose = ptvs[0]
                            
                                obj_copy = deepcopy(objectives)
                            
                                for obj_type, params in obj_copy.items():
                                    _scale_dose_param(params, target_dose)
                            
                                parsed_target_criteria[matched_roi] = obj_copy
                            case "SCRIPT_ZRING":
                                #Match: "CTV", "CTV_70", etc.
                                ctv_pattern = re.compile(r".*zRing(?:_(\d+))?$") #(r"^CTV(?:_(\d+))?$")
                                
                                for roi_name in self.roi_names:
                                    if roi_name not in self.roi_geometry_dict:
                                        continue
                                    if not self.roi_geometry_dict[roi_name][1]: #Check if contoured
                                        continue
                                    m = ctv_pattern.match(roi_name)
                                    if not m: continue
                                    obj_copy = deepcopy(objectives)
                                    
                                    #Dose handling
                                    for obj_type, params in obj_copy.items():
                                        if params.get("dose") == "95%":
                                            if m.group(1) is None:
                                                # CTV -> 100% of prescription
                                                params["dose"] = round(0.95 * float(self.beam_set.Prescription.PrimaryPrescriptionDoseReference.DoseValue/100),2)
                                            else:
                                                #CTV_## -> ## is prescription dose, adjusted to closest 0.01 Gy/fraction (e.g. CTV_50 -> dose=49.98)
                                                params["dose"] = round(0.95 * self.beam_set.FractionationPattern.NumberOfFractions*round(float(m.group(1))/self.beam_set.FractionationPattern.NumberOfFractions*100,0)/100,2)
                                                
                                    parsed_target_criteria[roi_name] = obj_copy
                            case _:
                                pass
                    # Non-SCRIPT targets
                    else:
                        if roi_key not in template_targets:
                            continue
                        parsed_target_criteria[roi_key] = deepcopy(objectives)
                        
                active_targets = {}
                active_oars = {}
                #TARGETS
                for roi in self.roi_names:
                    if roi not in parsed_target_criteria:
                        continue
                    active_targets[roi] = []
                    for obj_type, params in parsed_target_criteria[roi].items():
                        if obj_type == "max_contribution": params.setdefault("beam", [beam.Name for beam in self.beam_set.Beams]) #adds all beams to the objective by default
                        if "beam" in params: params["beam"] = _resolve_beam_list(params["beam"]) #Checks for unmatched beams
                        active_targets[roi].append({"objective_type": obj_type, "parameters": params, "enabled": True, "match_roi_name": roi})
                if study:
                    # Add unmatched template targets for studies
                    for roi in template_targets:
                        if roi not in active_targets:
                            active_targets[roi] = []
                            for obj_type, params in target_criteria.get(roi, {}).items():
                                if obj_type == "max_contribution": params.setdefault("beam", [beam.Name for beam in self.beam_set.Beams])
                                if "beam" in params: params["beam"] = _resolve_beam_list(params["beam"])
                                active_targets[roi].append({"objective_type": obj_type,"parameters": deepcopy(params),"enabled": False,"match_roi_name": ""})
                        
                #OARS
                if study:
                    oar_criteria = self.study_parameters.oar_objectives[study]
                    template_oars = set(self.study_parameters.oar_objectives[study].keys())
                else:
                    if self.template_name.get() == "Head & Neck - Bilateral 9 beams":
                        oar_criteria = {}
                        
                        for organ, constraints in self.template_oar_criteria.items():
                            oar_criteria[organ] = {}
                        
                            for key, value in constraints.items():
                                new_key = key.replace("*", "")
                        
                                if new_key in oar_criteria[organ]:
                                    i = 2
                                    while f"{new_key}{i}" in oar_criteria[organ]:
                                        i += 1
                                    new_key = f"{new_key}{i}"
                                oar_criteria[organ][new_key] = value
                    else:
                        #This will filter out any special criterias while testing 9 beams setup
                        oar_criteria = {organ: {constraint: value for constraint, value in constraints.items() if "*" not in constraint}
                                        for organ, constraints in self.template_oar_criteria.items() if any("*" not in constraint for constraint in constraints)}
                    template_oars = set(self.template_oar_templates[oar_template_key]) #Could use _criteria, but this will lead to a long list of rois.
                
                normalized_oars = {_normalize(oar) for oar in template_oars}
                template_lookup = {_normalize(oar): oar for oar in template_oars} #Used to check for incorrent naming, and to convert back to the right roi.
                
                for roi in self.roi_names:
                    if not roi in self.roi_geometry_dict:
                        continue
                    if not self.roi_geometry_dict[roi][1]: #Check if contoured
                        continue
                    if _normalize(roi) not in normalized_oars: #Check for rois with incorrect naming
                        continue
                    elif roi not in template_oars: #If incorrect, but can be converted - convert!
                        lookup_roi = template_lookup[_normalize(roi)]
                    else:
                        lookup_roi = roi #If correctly named
                    
                    enabled = True
                    active_oars[lookup_roi] = []
                    
                    for obj_type, params in oar_criteria[lookup_roi].items():
                        if obj_type == "max_contribution": params.setdefault("beam", [beam.Name for beam in self.beam_set.Beams])
                        if "beam" in params: params["beam"] = _resolve_beam_list(params["beam"])
                        active_oars[lookup_roi].append({"objective_type": obj_type,"parameters": deepcopy(params),"enabled": enabled,"match_roi_name": roi})
                        
                # Add unmatched template OARs
                for roi in template_oars:
                    if roi not in active_oars:
                        active_oars[roi] = []
                        
                        for obj_type, params in oar_criteria.get(roi, {}).items():
                            if obj_type == "max_contribution": params.setdefault("beam", [beam.Name for beam in self.beam_set.Beams])
                            if "beam" in params: params["beam"] = _resolve_beam_list(params["beam"])
                            active_oars[roi].append({"objective_type": obj_type,"parameters": deepcopy(params),"enabled": False,"match_roi_name": ""})
                
                active_targets = dict(sorted(active_targets.items(), key=lambda item: item[0].lower()))
                active_oars = dict(sorted(active_oars.items(), key=lambda item: item[0].lower()))
                return active_targets, active_oars
            
            def _set_dosegrid_to_struct(beamset, target_roi):
                _adjust_dose_grid_to_target_extent(
                        beamset = beamset,
                        exam = cc.get_current("Examination"),
                        target_roi = target_roi,
                        temp_box_roi = _unique_name("zzSCRIPT_TargetBox", self.roi_names),
                        temp_intersection_roi = _unique_name("zzSCRIPT_BODY_TargetExtent", self.roi_names))
            
            #Applies the optimization settings to the plan and beamset
            def _set_optimization_settings():
                with cc.CompositeAction("Script: Set optimization settings"):
                    self.beam_set.FractionDose.InputSettingsForFinalDose.ComputeDoseAveragedLet = True
                    self.plan.PlanOptimizations[0].OptimizationParameters.DoseCalculation.OptimizationDoseAlgorithm.IonMCHistoriesPerSpotForOptimization = int(self.optimization_settings_IonsPerSpot_variable.get())
                    self.plan.PlanOptimizations[0].OptimizationParameters.Algorithm.OptimalityTolerance = float(self.current_optimization_template.get("tolerance", 1e-8))
                    self.plan.PlanOptimizations[0].OptimizationParameters.Algorithm.MaxNumberOfIterations = int(self.optimization_settings_iterations_variable.get())
                    self.plan.PlanOptimizations[0].OptimizationParameters.PencilBeamScanningProperties.NumberOfIterationsBeforeSpotWeightBounding = int(self.optimization_settings_filtering_variable.get())
                    PositionUncertainty = 0.1*float(self.optimization_settings_robustness_variable.get())
                    DensityUncertainty = float(self.optimization_settings_density_variable.get())/100
                    self.plan.PlanOptimizations[0].OptimizationParameters.SaveRobustnessParameters(PositionUncertaintyAnterior=PositionUncertainty,
                                                                                                   PositionUncertaintyPosterior=PositionUncertainty,
                                                                                                   PositionUncertaintySuperior=PositionUncertainty, 
                                                                                                   PositionUncertaintyInferior=PositionUncertainty,
                                                                                                   PositionUncertaintyLeft=PositionUncertainty,
                                                                                                   PositionUncertaintyRight=PositionUncertainty,
                                                                                                   PositionUncertaintyFormation='Automatic', DensityUncertainty=DensityUncertainty)
                    dosegrid_in_mm = round(0.1*float(self.optimization_settings_dosegrid_variable.get()),1)
                    self.beam_set.SetDefaultDoseGrid(VoxelSize={ 'x': dosegrid_in_mm, 'y': dosegrid_in_mm, 'z': dosegrid_in_mm })
                    if self.optimization_settings_dosegrid_crop_variable.get():
                        _set_dosegrid_to_struct(self.beam_set, self.optimization_settings_dosegrid_crop_variable.get())
                    self.beam_set.FractionDose.UpdateDoseGridStructures()
            #Applies an objective to a roi
            def _set_optimization_objective(objective: dict[str, dict[str|int]], onRoi: str):
                key, parameters = objective["objective_type"], objective["parameters"]
                with cc.CompositeAction("Script: Add optimization objective"):
                    key = re.sub(r"\d+", "", key) #Remove any numbers for duplicate types
                    match key:
                        case "dfo":
                            func = self.plan.PlanOptimizations[0].AddOptimizationFunction(FunctionType="DoseFallOff", RoiName=onRoi, IsConstraint=parameters.get("contraint", False), RestrictAllBeamsIndividually=False, RestrictToBeams=parameters.get("beam", []), IsRobust=parameters.get("robust", False), RestrictToBeamSet=None, UseRbeDose=True)
                            func.DoseFunctionParameters.HighDoseLevel = _convert_dose(parameters.get("high", "100%"))*100
                            func.DoseFunctionParameters.LowDoseLevel = _convert_dose(parameters.get("low", 0))*100
                            func.DoseFunctionParameters.LowDoseDistance = parameters.get("distance", 1)
                            func.DoseFunctionParameters.AdaptToTargetDoseLevels = parameters.get("adapt", True)
                            func.DoseFunctionParameters.Weight = parameters.get("weight", 0)
                        case "uniform":
                            func = self.plan.PlanOptimizations[0].AddOptimizationFunction(FunctionType="UniformDose", RoiName=onRoi, IsConstraint=parameters.get("contraint", False), RestrictAllBeamsIndividually=False, RestrictToBeams=parameters.get("beam", []), IsRobust=parameters.get("robust", False), RestrictToBeamSet=None, UseRbeDose=True)
                            func.DoseFunctionParameters.DoseLevel = _convert_dose(parameters.get("dose", 0))*100
                            func.DoseFunctionParameters.Weight = parameters.get("weight", 0)
                        case "maxdvh":
                            func = self.plan.PlanOptimizations[0].AddOptimizationFunction(FunctionType="MaxDvh", RoiName=onRoi, IsConstraint=parameters.get("contraint", False), RestrictAllBeamsIndividually=False, RestrictToBeams=parameters.get("beam", []), IsRobust=parameters.get("robust", False), RestrictToBeamSet=None, UseRbeDose=True)
                            func.DoseFunctionParameters.DoseLevel = _convert_dose(parameters.get("dose", 0))*100
                            func.DoseFunctionParameters.IsAbsoluteVolume = True if parameters.get("absvol", 0) > 0 else False
                            if func.DoseFunctionParameters.IsAbsoluteVolume:
                                func.DoseFunctionParameters.AbsoluteVolume = parameters.get("absvol", 0)
                                func.DoseFunctionParameters.PercentVolume = parameters.get("relvol", 0)
                            func.DoseFunctionParameters.Weight = parameters.get("weight", 0)
                        case "max":
                            func = self.plan.PlanOptimizations[0].AddOptimizationFunction(FunctionType="MaxDose", RoiName=onRoi, IsConstraint=parameters.get("contraint", False), RestrictAllBeamsIndividually=False, RestrictToBeams=parameters.get("beam", []), IsRobust=parameters.get("robust", False), RestrictToBeamSet=None, UseRbeDose=True)
                            func.DoseFunctionParameters.DoseLevel = _convert_dose(parameters.get("dose", 0))*100
                            func.DoseFunctionParameters.Weight = parameters.get("weight", 0)
                        case "maxeud":
                            func = self.plan.PlanOptimizations[0].AddOptimizationFunction(FunctionType="MaxEud", RoiName=onRoi, IsConstraint=parameters.get("contraint", False), RestrictAllBeamsIndividually=False, RestrictToBeams=parameters.get("beam", []), IsRobust=parameters.get("robust", False), RestrictToBeamSet=None, UseRbeDose=True)
                            func.DoseFunctionParameters.DoseLevel = _convert_dose(parameters.get("dose", 0))*100
                            func.DoseFunctionParameters.EudParameterA = parameters.get("a", 1)
                            func.DoseFunctionParameters.Weight = parameters.get("weight", 0)
                        case "mindvh":
                            func = self.plan.PlanOptimizations[0].AddOptimizationFunction(FunctionType="MinDvh", RoiName=onRoi, IsConstraint=parameters.get("contraint", False), RestrictAllBeamsIndividually=False, RestrictToBeams=parameters.get("beam", []), IsRobust=parameters.get("robust", False), RestrictToBeamSet=None, UseRbeDose=True)
                            func.DoseFunctionParameters.DoseLevel = _convert_dose(parameters.get("dose", 0))*100
                            func.DoseFunctionParameters.IsAbsoluteVolume = True if parameters.get("absvol", 0) > 0 else False
                            if func.DoseFunctionParameters.IsAbsoluteVolume:
                                func.DoseFunctionParameters.AbsoluteVolume = parameters.get("absvol", 0)
                                func.DoseFunctionParameters.PercentVolume = parameters.get("relvol", 0)
                            func.DoseFunctionParameters.Weight = parameters.get("weight", 0)
                        case "min":
                            func = self.plan.PlanOptimizations[0].AddOptimizationFunction(FunctionType="MinDose", RoiName=onRoi, IsConstraint=parameters.get("contraint", False), RestrictAllBeamsIndividually=False, RestrictToBeams=parameters.get("beam", []), IsRobust=parameters.get("robust", False), RestrictToBeamSet=None, UseRbeDose=True)
                            func.DoseFunctionParameters.DoseLevel = _convert_dose(parameters.get("dose", 0))*100
                            func.DoseFunctionParameters.Weight = parameters.get("weight", 0)
                        case "mineud":
                            func = self.plan.PlanOptimizations[0].AddOptimizationFunction(FunctionType="MinEud", RoiName=onRoi, IsConstraint=parameters.get("contraint", False), RestrictAllBeamsIndividually=False, RestrictToBeams=parameters.get("beam", []), IsRobust=parameters.get("robust", False), RestrictToBeamSet=None, UseRbeDose=True)
                            func.DoseFunctionParameters.DoseLevel = _convert_dose(parameters.get("dose", 0))*100
                            func.DoseFunctionParameters.EudParameterA = parameters.get("a", 1)
                            func.DoseFunctionParameters.Weight = parameters.get("weight", 0)
                        case "max_contribution":
                            func = self.plan.PlanOptimizations[0].AddOptimizationFunction(FunctionType="MaxDose", RoiName=onRoi, IsConstraint=parameters.get("contraint", False), RestrictAllBeamsIndividually=False, RestrictToBeams=parameters.get("beam", []), IsRobust=parameters.get("robust", False), RestrictToBeamSet=None, UseRbeDose=True)
                            func.DoseFunctionParameters.DoseLevel = _convert_dose(parameters.get("dose", 0))*100
                            func.DoseFunctionParameters.Weight = parameters.get("weight", 0)
                        case _:
                            pass
            #This function applies all settings and optimization objectives
            def _apply_optimizaiton():
                self.progressbar.set_status("Applying settings")
                self.progressbar.update(steps=5, step=1)
                _set_optimization_settings() #Apply settings to plan/beamset
                #TARGETS
                self.progressbar.set_status("Validating targets")
                _sync_objectives_gui_to_model(self.optimization_active_targets_objective_rows, self.optimization_active_targets_objective_vars) #Sync target objectives from GUI
                self.progressbar.update(steps=5, step=2)
                progress_total, progress_current = len(self.active_targets), 0
                self.progressbar.set_status("Adding target objectives")
                for roi, objectives in self.active_targets.items():
                    for obj in objectives:
                        if not obj.get("enabled", False): continue
                        parameters = obj.get("parameters", {})
                        beams = parameters.get("beam")
                        if not beams: #If no beam specified
                            _set_optimization_objective(objective=obj,onRoi=obj["match_roi_name"]) #Apply current objective
                            continue
                        for single_beam in beams: #If beams are specified, one beam at a time
                            obj_per_beam = {**obj,"parameters": {**parameters,"beam": [single_beam]}}
                            _set_optimization_objective(objective=obj_per_beam,onRoi=obj["match_roi_name"])
                    self.progressbar.update(steps=5, step=3, sub=True, sub_steps=progress_total, sub_index=progress_current)
                    progress_current += 1
                #OARs
                self.progressbar.set_status("Validating OARs")
                _sync_objectives_gui_to_model(self.optimization_active_oars_objective_rows, self.optimization_active_oars_objective_vars) #Sync oar objectives from GUI
                self.progressbar.update(steps=5, step=4)
                progress_total, progress_current = len(self.active_oars), 0
                self.progressbar.set_status("Adding OAR objectives")
                for roi, objectives in self.active_oars.items():
                    for obj in objectives:
                        if not obj.get("enabled", False): continue
                        parameters = obj.get("parameters", {})
                        beams = parameters.get("beam")
                        if not beams: #If no beam specified
                            _set_optimization_objective(objective=obj,onRoi=obj["match_roi_name"]) #Apply current objective
                            continue
                        for single_beam in beams: #If beams are specified, one beam at a time
                            obj_per_beam = {**obj,"parameters": {**parameters,"beam": [single_beam]}}
                            _set_optimization_objective(objective=obj_per_beam,onRoi=obj["match_roi_name"])
                    self.progressbar.update(steps=5, step=5, sub=True, sub_steps=progress_total, sub_index=progress_current)
                    progress_current += 1
                self.progressbar.update(steps=5, step=5)
                self.progressbar.set_status("")
                self.progressbar.clear()
            
            self.progressbar.update(steps=3, step=0)
            #Cleanup
            for widget in list(self.template_content_frame.winfo_children())+list(extra_frame.winfo_children()):
                widget.destroy()
                
            #Current plan
            self.plan = rs_case.TreatmentPlans[self.plan_name.get()]
            self.beam_set = self.plan.BeamSets[0]
            self.progressbar.set_status("Processing objectives")
            self.progressbar.update(steps=3, step=1)
            
            #All structures
            self.roi_geometry_dict = {}            
            for roi in rs_case.TreatmentPlans[self.plan_name.get()].BeamSets[0].DependentSubStructureSet.RoiStructures:
                roi_name = roi.OfRoi.Name
                roi_hascontours = roi.HasContours()
                roi_type = roi.OfRoi.Type
                self.roi_geometry_dict[roi_name] = [roi.OfRoi, roi_hascontours, roi_type]
                
            #Grab optimization template and build objectives
            self.current_optimization_template = {}
            key = self._resolve_closest_template_name(self.template_name.get(), self.template_optimization_settings)
            self.current_optimization_template = self.template_optimization_settings[key]
            
            self.active_targets, self.active_oars = _build_active_rois()
            self.progressbar.set_status("Opening window")
            self.progressbar.update(steps=3, step=2)
            
            #Frame(main)
            self.optimization_frame = tk.Frame(self.template_content_frame, bg=colors.contentinterior_background)
            self.optimization_frame.grid(row=0, column=0, sticky="nsew")
            self.optimization_frame.columnconfigure(0, weight=1)
            self.optimization_frame.rowconfigure(0, weight=0) #Title+Button
            self.optimization_frame.rowconfigure(1, weight=0) #Separator
            self.optimization_frame.rowconfigure(2, weight=1) #Scrollable frame
            #Title
            self.optimization_label1 = ttk.Label(self.optimization_frame, text="Optimization", style="HeaderInterior.TLabel")
            self.optimization_label1.grid(row=0, column=0, padx=self.scale(5), pady=self.scale(5), sticky="nw")
            self.optimization_start_button = ttk.Button(self.optimization_frame, style="Start.TButton", text="Verify & Continue", command=lambda: (on_select_defocus(), _apply_optimizaiton()))
            self.optimization_start_button.grid(row=0, column=0, padx=self.scale(5), pady=self.scale(5), sticky="ne")
            Tooltip(widget=self.optimization_start_button, header=self.optimization_start_button["text"], text="This button starts the following process: \n - Updates Raystation optimization and planning parameters \n - Sync target objectives selections \n - Adds target objectives to Raystation \n - Sync oar objectives selections \n - Adds oar objectives to Raystation")
            self.optimization_separator1 = ttk.Separator(self.optimization_frame, orient="horizontal", style="InternalSeparator.TSeparator")
            self.optimization_separator1.grid(row=1, column=0, padx=0, pady=(self.scale(5),0), sticky="ew")
            #Scrollable Frame
            self.optimization_frame_scroll = ScrollableFrame(self.optimization_frame, colors, inner=True, invisible_scrollbar=False)
            self.optimization_frame_scroll.grid(row=2, column=0, sticky="nsew")
            self.optimization_frame_scroll.columnconfigure(0, weight=1)
            self.optimization_frame_scroll.inner_frame.columnconfigure(0, weight=1)
            #//// Settings
            self.optimization_settings_button1 = ttk.Button(self.optimization_frame_scroll.inner_frame, style="ContentInteriorHeaderButton.TButton", text="Settings", command=lambda: (on_select_defocus(), settings.toggle_buttons([self.optimization_settings_frame1])))
            self.optimization_settings_button1.grid(row=0, column=0, padx=self.scale(5), pady=self.scale(5), sticky="new")
            self.optimization_settings_frame1 = tk.Frame(self.optimization_frame_scroll.inner_frame, bg=colors.contentinterior_background)
            self.optimization_settings_frame1.grid(row=1, column=0, padx=self.scale(5), pady=self.scale(5), sticky="new")
            self.optimization_settings_frame1.grid_remove()
            self.optimization_settings_frame1.columnconfigure(0, weight=1)
            self.optimization_settings_frame1.columnconfigure(1, weight=1)
            if True:
                #Ions per spot
                self.optimization_settings_IonsPerSpot_label = ttk.Label(self.optimization_settings_frame1, text="Ions per spot", style="ContentInterior.TLabel")
                self.optimization_settings_IonsPerSpot_label.grid(row=0, column=0, padx=self.scale(5), pady=self.scale(5), sticky="ne")
                self.optimization_settings_IonsPerSpot_variable = tk.Variable()
                self.optimization_settings_IonsPerSpot_entry = ttk.Entry(self.optimization_settings_frame1, textvariable=self.optimization_settings_IonsPerSpot_variable, style="Entry1.TEntry", width=self.scale(10))
                self.optimization_settings_IonsPerSpot_entry.grid(row=0, column=1, padx=self.scale(5), pady=self.scale(5), sticky="nw")
                self.optimization_settings_IonsPerSpot_variable.set(self.current_optimization_template["ions"])
                #Iterations
                self.optimization_settings_iterations_label = ttk.Label(self.optimization_settings_frame1, text="Iterations", style="ContentInterior.TLabel")
                self.optimization_settings_iterations_label.grid(row=1, column=0, padx=self.scale(5), pady=self.scale(5), sticky="ne")
                self.optimization_settings_iterations_variable = tk.Variable()
                self.optimization_settings_iterations_entry = ttk.Entry(self.optimization_settings_frame1, textvariable=self.optimization_settings_iterations_variable, style="Entry1.TEntry", width=self.scale(10))
                self.optimization_settings_iterations_entry.grid(row=1, column=1, padx=self.scale(5), pady=self.scale(5), sticky="nw")
                self.optimization_settings_iterations_variable.set(self.current_optimization_template["iterations"])
                #Filtering
                self.optimization_settings_filtering_label = ttk.Label(self.optimization_settings_frame1, text="Filtering", style="ContentInterior.TLabel")
                self.optimization_settings_filtering_label.grid(row=2, column=0, padx=self.scale(5), pady=self.scale(5), sticky="ne")
                self.optimization_settings_filtering_variable = tk.Variable()
                self.optimization_settings_filtering_entry = ttk.Entry(self.optimization_settings_frame1, textvariable=self.optimization_settings_filtering_variable, style="Entry1.TEntry", width=self.scale(10))
                self.optimization_settings_filtering_entry.grid(row=2, column=1, padx=self.scale(5), pady=self.scale(5), sticky="nw")
                self.optimization_settings_filtering_variable.set(self.current_optimization_template["filtering"])
                #//Separator//
                self.optimization_settings_separator1 = ttk.Separator(self.optimization_settings_frame1, orient="horizontal", style="InternalSeparator.TSeparator")
                self.optimization_settings_separator1.grid(row=3, column=0, columnspan=2, padx=(self.scale(5),0), pady=self.scale(5), sticky="ew")
                #Robustness setup
                self.optimization_settings_robustness_label = ttk.Label(self.optimization_settings_frame1, text="Robust setup [mm]", style="ContentInterior.TLabel")
                self.optimization_settings_robustness_label.grid(row=4, column=0, padx=self.scale(5), pady=self.scale(5), sticky="ne")
                self.optimization_settings_robustness_variable = tk.Variable()
                self.optimization_settings_robustness_entry = ttk.Entry(self.optimization_settings_frame1, textvariable=self.optimization_settings_robustness_variable, style="Entry1.TEntry", width=self.scale(10))
                self.optimization_settings_robustness_entry.grid(row=4, column=1, padx=self.scale(5), pady=self.scale(5), sticky="nw")
                self.optimization_settings_robustness_variable.set(self.current_optimization_template["robustness"])
                #Density uncertainty
                self.optimization_settings_density_label = ttk.Label(self.optimization_settings_frame1, text="Robust density [%]", style="ContentInterior.TLabel")
                self.optimization_settings_density_label.grid(row=5, column=0, padx=self.scale(5), pady=self.scale(5), sticky="ne")
                self.optimization_settings_density_variable = tk.Variable()
                self.optimization_settings_density_entry = ttk.Entry(self.optimization_settings_frame1, textvariable=self.optimization_settings_density_variable, style="Entry1.TEntry", width=self.scale(10))
                self.optimization_settings_density_entry.grid(row=5, column=1, padx=self.scale(5), pady=self.scale(5), sticky="nw")
                self.optimization_settings_density_variable.set(self.current_optimization_template["density"])
                #//Separator//
                self.optimization_settings_separator1 = ttk.Separator(self.optimization_settings_frame1, orient="horizontal", style="InternalSeparator.TSeparator")
                self.optimization_settings_separator1.grid(row=6, column=0, columnspan=2, padx=(self.scale(5),0), pady=self.scale(5), sticky="ew")
                #Dose grid
                self.optimization_settings_dosegrid_label = ttk.Label(self.optimization_settings_frame1, text="Dose grid [mm]", style="ContentInterior.TLabel")
                self.optimization_settings_dosegrid_label.grid(row=7, column=0, padx=self.scale(5), pady=self.scale(5), sticky="ne")
                self.optimization_settings_dosegrid_variable = tk.Variable()
                self.optimization_settings_dosegrid_entry = ttk.Entry(self.optimization_settings_frame1, textvariable=self.optimization_settings_dosegrid_variable, style="Entry1.TEntry", width=self.scale(10))
                self.optimization_settings_dosegrid_entry.grid(row=7, column=1, padx=self.scale(5), pady=self.scale(5), sticky="nw")
                self.optimization_settings_dosegrid_variable.set(self.current_optimization_template["dosegrid"])
                #Crop dose grid
                ttk.Label(self.optimization_settings_frame1, text="Dose grid crop", style="ContentInterior.TLabel").grid(row=8, column=0, padx=self.scale(5), pady=self.scale(5), sticky="ne")
                self.optimization_settings_dosegrid_crop_variable = tk.Variable(value="")
                self.optimization_settings_dosegrid_crop_list = [""] + self.roi_names
                self.optimization_settings_dosegrid_crop_combo = ttk.Combobox(self.optimization_settings_frame1, style="ComboboxInterior.TCombobox", 
                             textvariable=self.optimization_settings_dosegrid_crop_variable,
                             values=self.optimization_settings_dosegrid_crop_list,
                             state="readonly",width=self.scale(25))
                self.optimization_settings_dosegrid_crop_combo.grid(row=8, column=1, sticky="nw", padx=self.scale(5), pady=self.scale(5))
                self.optimization_settings_dosegrid_crop_combo.bind("<<ComboboxSelected>>", lambda event: (on_select_defocus(event)))
                Tooltip(self.optimization_settings_dosegrid_crop_combo, 
                        "If a structure is selected, automatic dosegrid cropping \nis performed. Otherwise, this is handled by RayStation", 
                        "Dose grid crop")
                
            #//// Target objectives
            self.optimization_settings_button2 = ttk.Button(self.optimization_frame_scroll.inner_frame, style="ContentInteriorHeaderButton.TButton", text="Target objectives", command=lambda: (on_select_defocus(), settings.toggle_buttons([self.optimization_settings_frame2])))
            self.optimization_settings_button2.grid(row=2, column=0, padx=self.scale(5), pady=self.scale(5), sticky="new")
            self.optimization_settings_frame2 = tk.Frame(self.optimization_frame_scroll.inner_frame, bg=colors.contentinterior_background)
            self.optimization_settings_frame2.grid(row=3, column=0, padx=self.scale(5), pady=self.scale(5), sticky="new")
            self.optimization_settings_frame2.grid_remove()
            self.optimization_settings_frame2.columnconfigure(0, weight=0)
            self.optimization_settings_frame2.columnconfigure(1, weight=1)
            self.optimization_settings_frame2.columnconfigure(2, weight=0)
            self.optimization_settings_frame2.columnconfigure(3, weight=0)
            self.optimization_settings_frame2.columnconfigure(4, weight=1)
            self.optimization_settings_frame2.columnconfigure(5, weight=0)
            if True:
                #Connect backend to GUI
                self.optimization_active_targets_objective_rows = {}
                self.optimization_active_targets_objective_vars = {}
                
                padding_x = self.scale(15)
                ttk.Label(self.optimization_settings_frame2,text="Enabled",style="ContentInteriorHeader.TLabel").grid(row=0, column=0, sticky="ne", padx=(0,padding_x))
                ttk.Label(self.optimization_settings_frame2,text="ROI",style="ContentInteriorHeader.TLabel").grid(row=0, column=1, sticky="nw", padx=padding_x)
                ttk.Label(self.optimization_settings_frame2,text="Objective",style="ContentInteriorHeader.TLabel").grid(row=0, column=2, sticky="nw", padx=padding_x)
                ttk.Label(self.optimization_settings_frame2,text="Beams",style="ContentInteriorHeader.TLabel").grid(row=0, column=3, sticky="nw", padx=padding_x)
                ttk.Label(self.optimization_settings_frame2,text="Parameters",style="ContentInteriorHeader.TLabel").grid(row=0, column=4, sticky="nw", padx=padding_x)
                ttk.Label(self.optimization_settings_frame2,text="Match ROI",style="ContentInteriorHeader.TLabel").grid(row=0, column=5, sticky="nw", padx=(padding_x,0))
                ttk.Separator(self.optimization_settings_frame2, orient="horizontal", style="Table.TSeparator").grid(row=1, column=0, columnspan=6, padx=0, pady=(self.scale(5),0), sticky="ew")
                
                row_index = 0
                row_GUI_index = 2
                
                for roi, objectives in self.active_targets.items():
                    for obj in objectives:
                        enabled = obj["enabled"]
                        
                        obj_type = obj["objective_type"].replace("_", " ").title().replace(" ", "")
                        obj_type = obj_type[:7] if len(obj_type) > 7 else obj_type
                        obj_type = re.sub(r"\d+", "", obj_type)
                        match_roi = obj["match_roi_name"]
                        
                        beams = obj["parameters"].get("beam", [])
                        beam_text = "\n".join(beams) if beams else ""
                        
                        param_text = ", ".join(f"{k[:1].title()}={v}" for k, v in obj["parameters"].items() if k != "beam")
                        
                        enabled_var = tk.BooleanVar(value=enabled)
                        match_var = tk.StringVar(value=match_roi)
                        
                        self.optimization_active_targets_objective_vars[row_index] = {"enabled": enabled_var,"match_roi": match_var,}
                        self.optimization_active_targets_objective_rows[row_index] = obj
                        
                        ttk.Checkbutton(self.optimization_settings_frame2,variable=enabled_var,style="ContentInterior.TCheckbutton", command=_on_checkbox_clicked).grid(row=row_GUI_index, column=0, sticky="ne", padx=(0,padding_x))
                        ttk.Label(self.optimization_settings_frame2,text=roi,style="ContentInterior.TLabel").grid(row=row_GUI_index, column=1, sticky="nw", padx=padding_x)
                        ttk.Label(self.optimization_settings_frame2,text=obj_type,style="ContentInterior.TLabel").grid(row=row_GUI_index, column=2, sticky="nw", padx=padding_x)
                        ttk.Label(self.optimization_settings_frame2,text=beam_text,style="ContentInterior.TLabel",justify="left").grid(row=row_GUI_index, column=3, sticky="nw", padx=padding_x)
                        ttk.Label(self.optimization_settings_frame2,text=param_text,style="ContentInterior.TLabel").grid(row=row_GUI_index, column=4, sticky="nw", padx=padding_x)
                        ttk.Combobox(self.optimization_settings_frame2, style="ComboboxInterior.TCombobox", textvariable=match_var,values=self.roi_names,state="readonly",width=self.scale(25)).grid(row=row_GUI_index, column=5, sticky="nw", padx=(padding_x,0))
                        ttk.Separator(self.optimization_settings_frame2, orient="horizontal", style="Table.TSeparator").grid(row=row_GUI_index+1, column=0, columnspan=6, padx=0, pady=0, sticky="ew")
                        
                        row_index += 1
                        row_GUI_index += 2
            #//// Oar objectives
            self.optimization_settings_button3 = ttk.Button(self.optimization_frame_scroll.inner_frame, style="ContentInteriorHeaderButton.TButton", text="OAR objectives", command=lambda: (on_select_defocus(), settings.toggle_buttons([self.optimization_settings_frame3])))
            self.optimization_settings_button3.grid(row=4, column=0, padx=self.scale(5), pady=self.scale(5), sticky="new")
            self.optimization_settings_frame3 = tk.Frame(self.optimization_frame_scroll.inner_frame, bg=colors.contentinterior_background)
            self.optimization_settings_frame3.grid(row=5, column=0, padx=self.scale(5), pady=self.scale(5), sticky="new")
            self.optimization_settings_frame3.grid_remove()
            self.optimization_settings_frame3.columnconfigure(0, weight=0)
            self.optimization_settings_frame3.columnconfigure(1, weight=1)
            self.optimization_settings_frame3.columnconfigure(2, weight=0)
            self.optimization_settings_frame3.columnconfigure(3, weight=0)
            self.optimization_settings_frame3.columnconfigure(4, weight=1)
            self.optimization_settings_frame3.columnconfigure(5, weight=0)
            if True:
                #Connect backend to GUI
                self.optimization_active_oars_objective_rows = {}
                self.optimization_active_oars_objective_vars = {}
                
                padding_x = self.scale(15)
                ttk.Label(self.optimization_settings_frame3,text="Enabled",style="ContentInteriorHeader.TLabel").grid(row=0, column=0, sticky="ne", padx=(0,padding_x))
                ttk.Label(self.optimization_settings_frame3,text="ROI",style="ContentInteriorHeader.TLabel").grid(row=0, column=1, sticky="nw", padx=padding_x)
                ttk.Label(self.optimization_settings_frame3,text="Objective",style="ContentInteriorHeader.TLabel").grid(row=0, column=2, sticky="nw", padx=padding_x)
                ttk.Label(self.optimization_settings_frame3,text="Beams",style="ContentInteriorHeader.TLabel").grid(row=0, column=3, sticky="nw", padx=padding_x)
                ttk.Label(self.optimization_settings_frame3,text="Parameters",style="ContentInteriorHeader.TLabel").grid(row=0, column=4, sticky="nw", padx=padding_x)
                ttk.Label(self.optimization_settings_frame3,text="Match ROI",style="ContentInteriorHeader.TLabel").grid(row=0, column=5, sticky="nw", padx=(padding_x,0))
                ttk.Separator(self.optimization_settings_frame3, orient="horizontal", style="Table.TSeparator").grid(row=1, column=0, columnspan=6, padx=0, pady=(self.scale(5),0), sticky="ew")
                
                row_index = 0
                row_GUI_index = 2
                
                for roi, objectives in self.active_oars.items():
                    for obj in objectives:
                        enabled = obj["enabled"]
                        obj_type = obj["objective_type"].replace("_", " ").title().replace(" ", "")
                        obj_type = obj_type[:7] if len(obj_type) > 7 else obj_type
                        obj_type = re.sub(r"\d+", "", obj_type)
                        match_roi = obj["match_roi_name"]
                        
                        beams = obj["parameters"].get("beam", [])
                        beam_text = "\n".join(beams) if beams else ""
                        
                        param_text = ", ".join(f"{k[:1].title()}={v}" for k, v in obj["parameters"].items() if k != "beam")
                        
                        enabled_var = tk.BooleanVar(value=enabled)
                        match_var = tk.StringVar(value=match_roi)
                        
                        self.optimization_active_oars_objective_vars[row_index] = {"enabled": enabled_var,"match_roi": match_var,}
                        self.optimization_active_oars_objective_rows[row_index] = obj
                        
                        ttk.Checkbutton(self.optimization_settings_frame3,variable=enabled_var,style="ContentInterior.TCheckbutton", command=_on_checkbox_clicked).grid(row=row_GUI_index, column=0, sticky="ne", padx=(0,padding_x))
                        ttk.Label(self.optimization_settings_frame3,text=roi,style="ContentInterior.TLabel").grid(row=row_GUI_index, column=1, sticky="nw", padx=padding_x)
                        ttk.Label(self.optimization_settings_frame3,text=obj_type,style="ContentInterior.TLabel").grid(row=row_GUI_index, column=2, sticky="nw", padx=padding_x)
                        ttk.Label(self.optimization_settings_frame3,text=beam_text,style="ContentInterior.TLabel",justify="left").grid(row=row_GUI_index, column=3, sticky="nw", padx=padding_x)
                        ttk.Label(self.optimization_settings_frame3,text=param_text,style="ContentInterior.TLabel").grid(row=row_GUI_index, column=4, sticky="nw", padx=padding_x)
                        ttk.Combobox(self.optimization_settings_frame3, style="ComboboxInterior.TCombobox", textvariable=match_var,values=self.roi_names,state="readonly",width=self.scale(25)).grid(row=row_GUI_index, column=5, sticky="nw", padx=(padding_x,0))
                        ttk.Separator(self.optimization_settings_frame3, orient="horizontal", style="Table.TSeparator").grid(row=row_GUI_index+1, column=0, columnspan=6, padx=0, pady=0, sticky="ew")
                        
                        row_index += 1
                        row_GUI_index += 2
            
            self.progressbar.update(steps=3, step=3)
            self.progressbar.set_status("")
            self.progressbar.clear()
        
        def clinicalgoals():
            #Cleanup
            for widget in list(self.template_content_frame.winfo_children())+list(extra_frame.winfo_children()):
                widget.destroy()
            #Setup
            self.progressbar.set_status("Processing goals")
            self.progressbar.update(steps=3, step=1)
            self.plan = rs_case.TreatmentPlans[self.plan_name.get()]
            self.beam_set = self.plan.BeamSets[0]
            selected_template = self.template_name.get()
            #Prescription
            try:
                if not self._resolve_closest_template_name(self.template_name.get(), self.study_parameters.plan_prescription):
                    self.prescription_dose = self.beam_set.Prescription.PrimaryPrescriptionDoseReference.DoseValue
                else:
                    self.prescription_dose = 0
            except:
                messagebox.showerror("Error","Missing primary prescription!")
                return
            #Frame(main)
            self.clinicalgoals_frame = tk.Frame(self.template_content_frame, bg=colors.contentinterior_background)
            self.clinicalgoals_frame.grid(row=0, column=0, sticky="nsew")
            self.clinicalgoals_frame.columnconfigure(0, weight=1)
            self.clinicalgoals_frame.rowconfigure(0, weight=0) #Title+Button
            self.clinicalgoals_frame.rowconfigure(1, weight=0) #Separator
            self.clinicalgoals_frame.rowconfigure(2, weight=0) #Table headers
            self.clinicalgoals_frame.rowconfigure(3, weight=1) #Scrollable frame
            #Title
            self.clinicalgoals_label1 = ttk.Label(self.clinicalgoals_frame, text="Clinical Goals", style="HeaderInterior.TLabel")
            self.clinicalgoals_label1.grid(row=0, column=0, padx=self.scale(5), pady=self.scale(5), sticky="nw")
            self.clinicalgoals_start_button = ttk.Button(self.clinicalgoals_frame, style="Start.TButton", text="Verify & Continue", command=lambda: (on_select_defocus(), add_clinicalgoals()))
            self.clinicalgoals_start_button.grid(row=0, column=0, padx=self.scale(5), pady=self.scale(5), sticky="ne")
            Tooltip(widget=self.clinicalgoals_start_button, header=self.clinicalgoals_start_button["text"], text="This button starts the following process: \n - Adds clinical goals to Raystation")
            self.clinicalgoals_separator1 = ttk.Separator(self.clinicalgoals_frame, orient="horizontal", style="InternalSeparator.TSeparator")
            self.clinicalgoals_separator1.grid(row=1, column=0, padx=0, pady=(self.scale(5),0), sticky="ew")
            #Scrollable Frames
            self.clinicalgoals_frame_scroll1 = ScrollableFrame(self.clinicalgoals_frame, colors, inner=True, invisible_scrollbar=False)
            self.clinicalgoals_frame_scroll1.grid(row=3, column=0, sticky="nsew")
            self.clinicalgoals_frame_scroll1.columnconfigure(0, weight=1)
            self.clinicalgoals_frame_scroll1.inner_frame.columnconfigure(0, weight=1)
            self.clinicalgoals_table_frame = tk.Frame(self.clinicalgoals_frame_scroll1.inner_frame, bg=colors.contentinterior_background)
            self.clinicalgoals_table_frame.grid(row=0, column=0, padx=self.scale(5), pady=self.scale(5), sticky="new")
            self.clinicalgoals_table_frame.columnconfigure(0, weight=0)
            self.clinicalgoals_table_frame.columnconfigure(1, weight=1)
            self.clinicalgoals_table_frame.columnconfigure(2, weight=0)
            self.clinicalgoals_table_frame.columnconfigure(3, weight=0)
            self.clinicalgoals_table_frame.columnconfigure(4, weight=1)
            self.clinicalgoals_table_frame.columnconfigure(5, weight=0)
            self.clinicalgoals_table_frame.columnconfigure(6, weight=0)
            self.clinicalgoals_table_frame.columnconfigure(7, weight=0)
            self.clinicalgoals_table_frame.columnconfigure(8, weight=0)
            self.clinicalgoals_table_frame.columnconfigure(9, weight=0)
            self.clinicalgoals_table_frame.columnconfigure(10, weight=0)
            self.clinicalgoals_table_frame.columnconfigure(10, weight=0)
            #   Extra
            self.clinicalgoals_tools_title_frame = tk.Frame(extra_frame, bg=colors.content_background, height=self.template_main_frame.winfo_height()+self.template_navigation_frame.winfo_height())
            self.clinicalgoals_tools_title_frame.grid(row=0, column=0, pady=self.scale(5), sticky="nsew")
            self.clinicalgoals_tools_title_frame.columnconfigure(0, weight=1)
            self.clinicalgoals_tools_title_frame.grid_propagate(False)
            self.clinicalgoals_frame_scroll2 = ScrollableFrame(extra_frame, colors, inner=True, invisible_scrollbar=False)
            self.clinicalgoals_frame_scroll2.grid(row=1, column=0, sticky="nsew")
            self.clinicalgoals_frame_scroll2.columnconfigure(0, weight=1)
            self.clinicalgoals_frame_scroll2.inner_frame.columnconfigure(0, weight=1)
            self.clinicalgoals_tools_frame = tk.Frame(self.clinicalgoals_frame_scroll2.inner_frame, bg=colors.contentinterior_background)
            self.clinicalgoals_tools_frame.grid(row=0, column=0, sticky="new")
            #   Tools
            if True: #Variables
                self.filter_var = tk.StringVar()
                self.filter_options = ["show_all", "applicable_only", "enabled_only", "template_only", "disabled_in_template", "matched_rois_only"]
                self.sort_var = tk.StringVar()
                self.sort_options = ["roi", "type", "priority", "enabled_first", "unmatched_first"]
            
            #EQD2 convertion
            self.eqd2_view_enabled = False
            def toggle_eqd2_view():
                self.eqd2_view_enabled = not self.eqd2_view_enabled
                if self.eqd2_view_enabled:
                    self.clinicalgoals_backend.activate_eqd2_for_required(new_fx=self.beam_set.FractionationPattern.NumberOfFractions)
                else:
                    self.clinicalgoals_backend.deactivate_eqd2_all()
                    
                refresh_projection()
                
            ttk.Label(self.clinicalgoals_tools_title_frame, text="Clinical Goals Table Tools", style="Header1.TLabel").grid(row=0, column=0, padx=self.scale(5), sticky="new")
            self.clinicalgoals_tools_buttons_frame = tk.Frame(self.clinicalgoals_tools_title_frame, bg=colors.content_background)
            self.clinicalgoals_tools_buttons_frame.grid(row=1, column=0, pady=self.scale(5), sticky="sew")
            self.clinicalgoals_tools_buttons_frame.columnconfigure(0, weight=1)
            self.clinicalgoals_tools_buttons_frame.columnconfigure(1, weight=1)
            self.clinicalgoals_tools_view_button = ttk.Button(self.clinicalgoals_tools_buttons_frame, style="Standard.TButton", text="Filter/Sort", command=lambda: (on_select_defocus()))
            self.clinicalgoals_tools_view_button.grid(row=0, column=0, padx=self.scale(5), pady=self.scale(2), sticky="ew")
            self.clinicalgoals_tools_settings_button = ttk.Button(self.clinicalgoals_tools_buttons_frame, style="Standard.TButton", text="Settings", command=lambda: (on_select_defocus()))
            self.clinicalgoals_tools_settings_button.grid(row=0, column=1, padx=self.scale(5), pady=self.scale(2), sticky="ew")
            self.clinicalgoals_tools_warning_button = ttk.Button(self.clinicalgoals_tools_buttons_frame, style="Warning.TButton", text="Warnings \u26A0", command=lambda: (on_select_defocus()))
            self.clinicalgoals_tools_warning_button.grid(row=1, column=0, padx=self.scale(5), pady=self.scale(2), sticky="ew")
            self.clinicalgoals_tools_eqd2_button = ttk.Button(self.clinicalgoals_tools_buttons_frame, style="Standard.TButton", text="EQD2", command=lambda: (on_select_defocus(), toggle_eqd2_view()))
            self.clinicalgoals_tools_eqd2_button.grid(row=1, column=1, padx=self.scale(5), pady=self.scale(2), sticky="ew")
            self.clinicalgoals_tools_refresh_button = ttk.Button(self.clinicalgoals_tools_buttons_frame, style="Start.TButton", text="Refresh table", command=lambda: (on_select_defocus(), refresh_projection()))
            self.clinicalgoals_tools_refresh_button.grid(row=2, column=0, padx=self.scale(5), pady=self.scale(2), sticky="ew")
            self.clinicalgoals_tools_reset_button = ttk.Button(self.clinicalgoals_tools_buttons_frame, style="Stop.TButton", text="Reset all", command=lambda: (on_select_defocus(), clinicalgoals()))
            self.clinicalgoals_tools_reset_button.grid(row=2, column=1, padx=self.scale(5), pady=self.scale(2), sticky="ew")
            
            #   Tools - Frame
            if True:
                tool_frames = []
                #Filter/Sort
                self.clinicalgoals_tools_view_frame = tk.Frame(self.clinicalgoals_tools_frame, bg=colors.contentinterior_background)
                self.clinicalgoals_tools_view_frame.grid(row=0, column=0, sticky="new")
                #self.clinicalgoals_tools_view_frame.grid_remove()
                tool_frames.append(self.clinicalgoals_tools_view_frame)
                ttk.Label(self.clinicalgoals_tools_view_frame, text="Filter/Sort", style="HeaderInterior.TLabel").grid(row=0, column=0, padx=self.scale(5), pady=self.scale(5), sticky="nw")
                ttk.Separator(self.clinicalgoals_tools_view_frame, orient="horizontal", style="InternalSeparator.TSeparator").grid(row=1, column=0, padx=0, pady=self.scale(5), sticky="nw")
                
                ttk.Label(self.clinicalgoals_tools_view_frame, text="Filter", style="ContentInteriorHeader.TLabel").grid(row=2, column=0, padx=self.scale(5), pady=self.scale(5), sticky="new")
                self.clinicalgoals_tools_filter_combobox = ttk.Combobox(self.clinicalgoals_tools_view_frame, style="ComboboxInterior.TCombobox", textvariable=self.filter_var, values=self.filter_options, width=self.scale(20), state="readonly")
                self.clinicalgoals_tools_filter_combobox.configure(font=settings.combointerior_font)
                self.clinicalgoals_tools_filter_combobox.grid(row=3, column=0, padx=self.scale(5), sticky="new")
                self.clinicalgoals_tools_filter_combobox.bind("<<ComboboxSelected>>", lambda event: (on_select_defocus(event), refresh_projection(filter_mode=self.filter_var.get(), sort_mode=self.sort_var.get())))
                if self._resolve_closest_template_name(self.template_name.get(), self.study_parameters.target_goals):
                    self.filter_var.set("template_only")
                else:
                    self.filter_var.set("enabled_only")
                    
                
                ttk.Label(self.clinicalgoals_tools_view_frame, text="Sorting", style="ContentInteriorHeader.TLabel").grid(row=4, column=0, padx=self.scale(5), pady=self.scale(5), sticky="new")
                self.clinicalgoals_tools_sort_combobox = ttk.Combobox(self.clinicalgoals_tools_view_frame, style="ComboboxInterior.TCombobox", textvariable=self.sort_var, values=self.sort_options, width=self.scale(20), state="readonly")
                self.clinicalgoals_tools_sort_combobox.configure(font=settings.combointerior_font)
                self.clinicalgoals_tools_sort_combobox.grid(row=5, column=0, padx=self.scale(5), sticky="new")
                self.clinicalgoals_tools_sort_combobox.bind("<<ComboboxSelected>>", lambda event: (on_select_defocus(event), refresh_projection(filter_mode=self.filter_var.get(), sort_mode=self.sort_var.get())))
                self.sort_var.set("roi")
                
                
                #Settings
                self.clinicalgoals_tools_settings_frame = tk.Frame(self.clinicalgoals_tools_frame, bg=colors.contentinterior_background)
                self.clinicalgoals_tools_settings_frame.grid(row=1, column=0, sticky="new")
                self.clinicalgoals_tools_settings_frame.grid_remove()
                tool_frames.append(self.clinicalgoals_tools_settings_frame)
                #Warnings
                self.clinicalgoals_tools_warnings_frame = tk.Frame(self.clinicalgoals_tools_frame, bg=colors.contentinterior_background)
                self.clinicalgoals_tools_warnings_frame.grid(row=2, column=0, sticky="new")
                self.clinicalgoals_tools_warnings_frame.grid_remove()
                tool_frames.append(self.clinicalgoals_tools_warnings_frame)
                #EQD2
                self.clinicalgoals_tools_eqd2_frame = tk.Frame(self.clinicalgoals_tools_frame, bg=colors.contentinterior_background)
                self.clinicalgoals_tools_eqd2_frame.grid(row=3, column=0, sticky="new")
                self.clinicalgoals_tools_eqd2_frame.grid_remove()
                tool_frames.append(self.clinicalgoals_tools_eqd2_frame)
                
                
            #Construct backend from from clinical goals library
            prescribed_fx = self.beam_set.FractionationPattern.NumberOfFractions
            self.clinicalgoals_backend = _ClinicalGoalBackend()
            self.clinicalgoals_library = ROI_goals()
            
            study_targets = self._resolve_closest_template_name(self.template_name.get(), self.study_parameters.target_goals)
            target_library = self.study_parameters.target_goals[study_targets] if study_targets else self.clinicalgoals_library.targets
            study_oars = self._resolve_closest_template_name(self.template_name.get(), self.study_parameters.oar_goals)
            oar_library = self.study_parameters.oar_goals[study_oars] if study_oars else self.clinicalgoals_library.oars
            
            self.clinicalgoals_backend.build_from_library(oar_library, target_library, self.clinicalgoals_library.abbreviations, self.roi_names, self.prescription_dose/100, prescribed_fx)
            self.clinicalgoals_backend.reconcile_rois(self.roi_names)
            self.clinicalgoals_backend.parse_constraints()
            self.clinicalgoals_backend.apply_applicability(roi_names=self.roi_names, n_fractions=prescribed_fx, selected_template=selected_template, abbreviations=self.clinicalgoals_library.abbreviations)
            #Construct projection
            def _add_separator(row: int, style: str):
                sep = ttk.Separator(self.clinicalgoals_table_frame,orient="horizontal",style=style)
                sep.grid(row=row,column=0,columnspan=12,sticky="ew")
            def refresh_projection(filter_mode: str = self.filter_var.get(), sort_mode: str = self.sort_var.get()):
                print(filter_mode, sort_mode)
                for child in self.clinicalgoals_table_frame.winfo_children():
                    child.destroy()
                selected_template = self.template_name.get()
                self.projection = self.clinicalgoals_backend.get_projection(filter_mode=filter_mode, sort_mode=sort_mode, selected_template=selected_template)
                padding_x = self.scale(10) if not self.eqd2_view_enabled else self.scale(2)
                if True: #Headers with tooltips
                    header_label1 = ttk.Label(self.clinicalgoals_table_frame, text="Active", style="ContentInteriorHeader.TLabel")
                    header_label1.grid(row=0, column=0, sticky="w", padx=(0,padding_x))
                    Tooltip(widget=header_label1, header=header_label1["text"], text="Enabled clinical goals will be transfered to Raystation \n - The script pre-selects goals based on various plan parameters")
                    header_label2 = ttk.Label(self.clinicalgoals_table_frame, text="ROI", style="ContentInteriorHeader.TLabel")
                    header_label2.grid(row=0, column=1, sticky="w", padx=padding_x)
                    Tooltip(widget=header_label2, header=header_label2["text"], text="The name of the ROI that is intended for this clinical goal \n - The user can assign a different ROI to this clinical goal")
                    header_label3 = ttk.Label(self.clinicalgoals_table_frame, text="Match", style="ContentInteriorHeader.TLabel")
                    header_label3.grid(row=0, column=2, sticky="w", padx=padding_x)
                    Tooltip(widget=header_label3, header=header_label3["text"], text="The name of the ROI that will be assigned to this clinical goal \n - The script automatically assign matching ROI names \n - The user can assign a different ROI from the menu")
                    header_label4 = ttk.Label(self.clinicalgoals_table_frame, text="Pri", style="ContentInteriorHeader.TLabel")
                    header_label4.grid(row=0, column=3, sticky="w", padx=padding_x)
                    Tooltip(widget=header_label4, header=header_label4["text"], text="The priority of the clinical goal \n - 1 is high, with increasing numbers indicating lower priority")
                    header_label5 = ttk.Label(self.clinicalgoals_table_frame, text="Goal", style="ContentInteriorHeader.TLabel")
                    header_label5.grid(row=0, column=4, sticky="w", padx=padding_x)
                    Tooltip(widget=header_label5, header=header_label5["text"], text="The clinical goal Dose-Volume-parameters \n - The dose component can be overwritten by EQD2 calculations")
                    header_label6 = ttk.Label(self.clinicalgoals_table_frame, text="Template", style="ContentInteriorHeader.TLabel")
                    header_label6.grid(row=0, column=5, sticky="w", padx=padding_x)
                    Tooltip(widget=header_label6, header=header_label6["text"], text="The template or procedure of which the clinical goal originates")
                    header_label7 = ttk.Label(self.clinicalgoals_table_frame, text="Comment", style="ContentInteriorHeader.TLabel")
                    header_label7.grid(row=0, column=6, sticky="w", padx=padding_x)
                    Tooltip(widget=header_label7, header=header_label7["text"], text="An automatic comment, which \nmay state reasons for invalidation")
                    if self.eqd2_view_enabled:
                        header_label8 = ttk.Label(self.clinicalgoals_table_frame, text="a/b", style="ContentInteriorHeader.TLabel")
                        header_label8.grid(row=0, column=8, sticky="ew", padx=(0,padding_x))
                        Tooltip(widget=header_label8, header=header_label8["text"], text="Alpha beta ratio may be different for different \nclinical goal endpoints for the same OAR")
                        header_label9 = ttk.Label(self.clinicalgoals_table_frame, text="Active", style="ContentInteriorHeader.TLabel")
                        header_label9.grid(row=0, column=9, sticky="ew", padx=(0,padding_x))
                        Tooltip(widget=header_label9, header=header_label9["text"], text="EQD2 convertion will be be transfered to Raystation if enabled")
                        header_label10 = ttk.Label(self.clinicalgoals_table_frame, text="Fx", style="ContentInteriorHeader.TLabel")
                        header_label10.grid(row=0, column=10, sticky="ew", padx=(0,padding_x))
                        Tooltip(widget=header_label10, header=header_label10["text"], text="The old and new fractionations used \nin the calculation of the new dose tolerance")
                        header_label11 = ttk.Label(self.clinicalgoals_table_frame, text="New dose", style="ContentInteriorHeader.TLabel")
                        header_label11.grid(row=0, column=11, sticky="ew", padx=(0,padding_x))
                        Tooltip(widget=header_label11, header=header_label11["text"], text="The new dose components of the clinical goal")
                        
                row_index = 1
                prev_roi = None
                
                for cg in self.projection:
                    current_roi = cg.roi_intended
                    
                    # Separator row
                    if prev_roi is None or current_roi != prev_roi:
                        _add_separator(row_index, style="Table.TSeparator")       # dark
                    else:
                        pass#_add_separator(row_index, style="TableLight.TSeparator") # light
                        
                    row_index += 1
                    
                    
                    #Enable
                    enabled_var = tk.BooleanVar(value=cg.enabled)
                    def _on_enabled_toggle(var=enabled_var, cg=cg):
                        self.clinicalgoals_table_frame.focus_set()
                        if cg.roi_match:
                            cg.enabled = var.get()
                        elif var == True:
                            messagebox.showerror("Error", "Cannot enable this clincial goal, because no matching roi is selected!")
                            var.set(False)
                        else:
                            cg.enabled = var.get()
                    ttk.Checkbutton(self.clinicalgoals_table_frame, variable=enabled_var, command=_on_enabled_toggle, style="ContentInterior.TCheckbutton").grid(row=row_index, column=0, sticky="e", padx=(0,padding_x))
                    #ROI name
                    if prev_roi is None or current_roi != prev_roi:
                        ttk.Label(self.clinicalgoals_table_frame, text=cg.roi_intended, style="ContentInterior.TLabel").grid(row=row_index, column=1, sticky="w")
                    #ROI match combobox
                    roi_match_var = tk.StringVar(value=cg.roi_match or "")
                    def _on_roi_match(event=None, cg=cg, var=roi_match_var):
                        on_select_defocus(event)
                        val = var.get()
                        cg.roi_match = val if val else None
                    def _block_scroll(event): 
                        on_select_defocus(event)
                        return "break"
                    cb = ttk.Combobox(self.clinicalgoals_table_frame, values=self.roi_names, textvariable=roi_match_var, state="readonly", style="ComboboxInterior.TCombobox", width=self.scale(25))
                    cb.bind("<<ComboboxSelected>>", _on_roi_match)
                    cb.bind("<MouseWheel>", _block_scroll)
                    cb.grid(row=row_index, column=2, sticky="ew", padx=padding_x)
                    #Priority
                    ttk.Label(self.clinicalgoals_table_frame, text=str(cg.cg_definition["priority"]), style="ContentInterior.TLabel").grid(row=row_index, column=3, padx=padding_x)
                    #Goal
                    ttk.Label(self.clinicalgoals_table_frame, text=self.clinicalgoals_backend._format_constraint(cg), style="ContentInterior.TLabel").grid(row=row_index, column=4, sticky="w", padx=padding_x)
                    #Template
                    t_label = ttk.Label(self.clinicalgoals_table_frame, text=",".join(cg.cg_definition.get("template", "")), style="ContentInterior.TLabel")
                    t_label.grid(row=row_index, column=5, sticky="ew", padx=padding_x)
                    if len(cg.cg_definition.get("template", [])) > 0:
                        tooltip_text = [self.clinicalgoals_library.abbreviations[s] for s in cg.cg_definition.get("template", [])]
                        Tooltip(widget=t_label, text="\n".join(tooltip_text), header="Templates valid for this clinical goal", delay=100)
                    #Comment
                    label = ttk.Label(self.clinicalgoals_table_frame, text="", style="ContentInterior.TLabel", justify="left")
                    label.grid(row=row_index, column=6, sticky="ew", padx=padding_x)
                    if len(cg.inapplicable_reasons) > 0:
                        label["text"] = "Invalid" 
                        Tooltip(widget=label, text="\n".join(cg.inapplicable_reasons), header="Reasons this clinical goal is invalid", delay=100)
                    
                    #EQD2 convertion
                    if self.eqd2_view_enabled:
                        #AB
                        ttk.Label(self.clinicalgoals_table_frame,text=str(cg.alphabeta),style="ContentInterior.TLabel").grid(row=row_index, column=8, padx=padding_x)
                        #Enable eqd2-convertion
                        enabled_eqd2_var = tk.BooleanVar(value=cg.dose_component.eqd2_enabled)
                        def _on_eqd2_toggle(var=enabled_eqd2_var, cg=cg):
                            self.clinicalgoals_table_frame.focus_set()
                            cg.dose_component.eqd2_enabled = var.get()
                            cg.dose_component._resolve(old_fx=cg.cg_definition.get('defaultfx'), new_fx=prescribed_fx, ab=cg.alphabeta)
                        ttk.Checkbutton(self.clinicalgoals_table_frame, variable=enabled_eqd2_var, command=_on_eqd2_toggle, style="ContentInterior.TCheckbutton").grid(row=row_index, column=9, sticky="e", padx=(0,padding_x))
                        #Fractionation
                        fx_text = f"{cg.cg_definition.get('defaultfx')}->{prescribed_fx}" if cg.cg_definition.get('defaultfx', None) is not None else "N/A"
                        ttk.Label(self.clinicalgoals_table_frame, text=fx_text, style="ContentInterior.TLabel").grid(row=row_index, column=10, padx=padding_x)
                        #Converted dose tolerance
                        ttk.Label(self.clinicalgoals_table_frame, text=cg.dose_component.values_resolved, style="ContentInterior.TLabel").grid(row=row_index, column=11, padx=padding_x)
                    
                    row_index += 1
                    prev_roi = current_roi
                if self.eqd2_view_enabled:
                    ttk.Separator(self.clinicalgoals_table_frame, orient="vertical", style="Table.TSeparator").grid(row=0,column=7,rowspan=row_index,sticky="ns",padx=5)
            
            self.progressbar.set_status("Opening window")
            self.progressbar.update(steps=3, step=2)
            refresh_projection(filter_mode=self.filter_var.get(), sort_mode="roi")
            self.progressbar.update(steps=3, step=3)
            self.progressbar.set_status("")
            self.progressbar.clear()
            
            
            
            #Vertikal separator mellom grupper.
            #Legge inn comboboxer og knapper på høyre side
            def add_clinicalgoals():
                length = len(self.clinicalgoals_backend.clinical_goals)+1
                cg_counter = 1
                self.progressbar.update(steps=length, step=cg_counter)
                self.progressbar.set_status("Adding clinical goals")
                
                with cc.CompositeAction("Add all clinical goals"):
                    try:
                        if not self._resolve_closest_template_name(self.template_name.get(), self.study_parameters.plan_prescription):
                            prescription_dose = self.beam_set.Prescription.PrimaryPrescriptionDoseReference.DoseValue
                        else:
                            prescription_dose = 0
                    except:
                        messagebox.showerror("Error","Missing primary prescription!")
                        raise
                    for goal in self.clinicalgoals_backend.clinical_goals:
                        self.progressbar.update(steps=length, step=cg_counter)
                        cg_counter += 1
                        if not goal.enabled or not goal.roi_match: continue
                        if goal.constraint_axis == "Dose": #Determine main parameter and tolerances
                            tmp_parameter = goal.volume_component.values[0]
                            tmp_primary = goal.dose_component.values_resolved[0]
                            tmp_secondary = goal.dose_component.values_resolved[1] if len(goal.dose_component.values_resolved) > 1 else None
                            if goal.dose_component.unit == "%":
                                tmp_primary = self.clinicalgoals_backend._convert_dose(tmp_primary, prescription_dose)
                                if tmp_secondary is not None:
                                    tmp_secondary = self.clinicalgoals_backend._convert_dose(tmp_secondary, prescription_dose)
                        else:
                            tmp_parameter = goal.dose_component.values_resolved[0]
                            if goal.dose_component.unit == "%":
                                tmp_parameter = self.clinicalgoals_backend._convert_dose(tmp_parameter, prescription_dose)
                            tmp_primary = goal.volume_component.values[0]
                            tmp_secondary = goal.volume_component.values[1] if len(goal.volume_component.values) > 1 else None
                        try:
                            add_clinicalgoal(beamset = self.beam_set, 
                                             roi = goal.roi_match, 
                                             cg_type = goal.constraint_axis if not goal.volume_component.values == [None] else goal.volume_component.unit, 
                                             absolute_volume = True if goal.volume_component.unit == "cc" else False,
                                             cg_parameter = tmp_parameter,
                                             cg_primary = tmp_primary,
                                             cg_secondary = tmp_secondary,
                                             cg_priority = goal.cg_definition.get("priority"),
                                             associtate=False,
                                             cg_criteria="AtMost" if not goal.AtLeast else "AtLeast"
                                             )
                        except Exception as e:
                            print(f"Unable to add clinical goal, using associtate=True: \n\n{goal}")
                            print(f"Error:\n{e}")
                            raise
                self.progressbar.set_status("")
                self.progressbar.clear()
            
            def add_clinicalgoal(beamset, roi: str, cg_type: str, absolute_volume: bool = False, cg_primary: int | float = 0, cg_secondary: int | float | None = None, cg_parameter: int | float = 0, cg_priority: int = 0, compare: bool = False, associtate: bool = False, cg_criteria: str = "AtMost"):
                PrimaryAcceptanceLevel = cg_primary
                SecondaryAcceptanceLevel = cg_secondary
                ParameterValue = cg_parameter
                GoalCriteria = cg_criteria
                match cg_type:
                    case "Volume":
                        if not absolute_volume:
                            GoalType = "VolumeAtDose"
                            if PrimaryAcceptanceLevel > 1: PrimaryAcceptanceLevel = PrimaryAcceptanceLevel/100
                            if SecondaryAcceptanceLevel:
                                if SecondaryAcceptanceLevel > 1: SecondaryAcceptanceLevel = SecondaryAcceptanceLevel/100
                        else:
                            GoalType = "AbsoluteVolumeAtDose"
                        ParameterValue = round(ParameterValue * 100,0)
                    case "Dose":
                        if not absolute_volume:
                            GoalType = "DoseAtVolume"
                            if ParameterValue > 1: ParameterValue = ParameterValue/100
                        else:
                            GoalType = "DoseAtAbsoluteVolume"
                        PrimaryAcceptanceLevel = round(PrimaryAcceptanceLevel * 100,0)
                        if SecondaryAcceptanceLevel: SecondaryAcceptanceLevel = round(SecondaryAcceptanceLevel * 100,0)
                    case "Dmean":
                        GoalType = "AverageDose"
                        ParameterValue = 0
                        PrimaryAcceptanceLevel = round(PrimaryAcceptanceLevel * 100,0)
                        if SecondaryAcceptanceLevel: SecondaryAcceptanceLevel = round(SecondaryAcceptanceLevel * 100,0)
                    case "Dmin":
                        GoalType = "DoseAtVolume"
                        ParameterValue = 1
                        PrimaryAcceptanceLevel = round(PrimaryAcceptanceLevel * 100,0)
                        if SecondaryAcceptanceLevel: SecondaryAcceptanceLevel = round(SecondaryAcceptanceLevel * 100,0)
                    case "Dmax":
                        GoalType = "DoseAtVolume"
                        ParameterValue = 0
                        PrimaryAcceptanceLevel = round(PrimaryAcceptanceLevel * 100,0)
                        if SecondaryAcceptanceLevel: SecondaryAcceptanceLevel = round(SecondaryAcceptanceLevel * 100,0)
                self.plan.TreatmentCourse.EvaluationSetup.AddClinicalGoal(RoiName=roi, 
                                                                          GoalCriteria=GoalCriteria, 
                                                                          GoalType=GoalType, 
                                                                          PrimaryAcceptanceLevel=PrimaryAcceptanceLevel, 
                                                                          SecondaryAcceptanceLevel=SecondaryAcceptanceLevel, 
                                                                          ParameterValue=ParameterValue, 
                                                                          IsComparativeGoal=compare, 
                                                                          BeamSet=beamset, 
                                                                          Priority=cg_priority, 
                                                                          AssociateToPlan=associtate)
        
        #Select template and plan
        self.progressbar.update(steps=3, step=3)
        self.template_planning_title_label = ttk.Label(self.template_main_frame, text="Template Planning", style="Header1.TLabel")
        self.template_planning_title_label.grid(row=0, column=0, padx=self.scale(5), pady=self.scale(5), sticky="w")
        
        self.template_label = ttk.Label(self.template_main_frame, text="Select template", style="Content.TLabel")
        self.template_label.grid(row=1, column=0, padx=self.scale(5), pady=self.scale(5), sticky="e")
        self.template_name = tk.Variable()
        self.template_combobox = ttk.Combobox(self.template_main_frame, style="Combobox1.TCombobox", textvariable=self.template_name, values=self.templates, width=self.scale(50), state="readonly")
        self.template_combobox.configure(font=settings.combo_font)
        self.template_combobox.grid(row=1, column=1, padx=self.scale(5), pady=self.scale(5), sticky="e")
        self.template_combobox.bind("<<ComboboxSelected>>", on_template_change)
        Tooltip(widget=self.template_combobox, header="Template selection", text="Select a template in the list of supported templates \n - If you select a new template, all tabs will be reset")
        
        self.plan_title_label = ttk.Label(self.template_main_frame, text="Plan name", style="Content.TLabel")
        self.plan_title_label.grid(row=2, column=0, padx=self.scale(5), pady=self.scale(5), sticky="e")
        self.plan_name = tk.Variable()
        self.plan_names = []
        if rs_case:
            self.plan_list = rs_case.TreatmentPlans
            try:
                self.plan_name.set(cc.get_current("Plan").Name)
            except:
                pass
        else:
            self.plan_list = []
        for plan in self.plan_list:
            self.plan_names.append(plan.Name)
        self.plan_name_combobox = ttk.Combobox(self.template_main_frame,style="Combobox1.TCombobox",textvariable=self.plan_name, values=self.plan_names, width=self.scale(50), state="readonly")
        self.plan_name_combobox.configure(font=settings.combo_font)
        self.plan_name_combobox.grid(row=2, column=1, padx=self.scale(5), pady=self.scale(5), sticky="e")
        self.plan_name_combobox.bind("<<ComboboxSelected>>", on_template_change)
        Tooltip(widget=self.plan_name_combobox, header="Plan selection", text="Select a plan in the list of avaliable plans from this patient \n - If no plan is available, you can create one from the [New plan] tab below \n - If you select a new plan, all tabs will be reset")
        self.progressbar.set_status("")
        self.progressbar.clear()

#A class for a frame that is scrollable. Used by adding this frame to a parent, then all children are scrollable. Use .inner_frame for assigning children widgets
class ScrollableFrame(ttk.Frame): 
    def __init__(self, parent, colors, inner: bool = False, invisible_scrollbar: bool = True, *args, **kwargs):
        super().__init__(parent, *args, **kwargs)
        
        #Create the main canvas
        if not inner: 
            self.canvas = tk.Canvas(self, borderwidth=0, highlightthickness=0, bg=colors.content_background)
        else:
            self.canvas = tk.Canvas(self, borderwidth=0, highlightthickness=0, bg=colors.contentinterior_background)
        self.canvas.pack(side="left", fill="both", expand=True)
        
        # Optional scrollbar
        if not invisible_scrollbar:
            self.scrollbar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
            self.scrollbar.pack(side="right", fill="y")
            self.canvas.configure(yscrollcommand=self.scrollbar.set)
        
        #Scrollable frame
        if not inner: 
            self.inner_frame = ttk.Frame(self.canvas, style="Scrollable.TFrame")
        else:
            self.inner_frame = ttk.Frame(self.canvas, style="ScrollableInner.TFrame")
        self.inner_window = self.canvas.create_window((0, 0), window=self.inner_frame, anchor="nw")
        
        #Bind configuration updates
        self.inner_frame.bind("<Configure>", self._on_frame_configure)
        self.canvas.bind("<Configure>", self._on_canvas_configure)
        self._bind_mousewheel()
        
        #Store colors for future style updates
        self.colors = colors
    
    #Scroll handling
    def _on_frame_configure(self, event):
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        
    def _on_canvas_configure(self, event):
        self.canvas.itemconfig(self.inner_window, width=event.width)
        
    def _on_mousewheel(self, event):
        if event.num == 5 or event.delta == -120:
            self.canvas.yview_scroll(1, "units")
        elif event.num == 4 or event.delta == 120:
            self.canvas.yview_scroll(-1, "units")
            
    def _bind_mousewheel(self):
        self.inner_frame.bind("<Enter>", self._bind_to_mousewheel)
        self.inner_frame.bind("<Leave>", self._unbind_from_mousewheel)
        
    def _bind_to_mousewheel(self, event):
        self.canvas.bind_all("<MouseWheel>", self._on_mousewheel)
        self.canvas.bind_all("<Button-4>", self._on_mousewheel)
        self.canvas.bind_all("<Button-5>", self._on_mousewheel)
        
    def _unbind_from_mousewheel(self, event):
        self.canvas.unbind_all("<MouseWheel>")
        self.canvas.unbind_all("<Button-4>")
        self.canvas.unbind_all("<Button-5>")

class ArtefactDetect:
    # ---------- low-level byte -> mask helper ----------
    @staticmethod
    def _bytes_to_bool_mask(bytes_1d, nx, ny, nz, thresh=100):
        arr = np.frombuffer(bytes_1d, dtype=np.uint8)
        if arr.size != nx * ny * nz:
            raise RuntimeError("GetRoiGeometryAsVoxels returned unexpected length")
        return (arr.reshape((nz, ny, nx)) > thresh)  # shape (z,y,x)

    # ---------- robust PixelData -> (img, corner_cm, voxel_cm, nr_vox) ----------
    @staticmethod
    def extract_image_array_from_stack(image_stack):
        """
        Return: img (z,y,x float32 HU), corner_cm (x,y,z), voxel_cm (x,y,z), nr_vox (nx,ny,nz)
        Handles per-slice byte buffers and 16-bit stored pixel data.
        Also applies simple stored->HU rescale if ConversionParameters present.
        Replaces sentinel values (< -2000 and common) with air (-1024).
        """
        corner = image_stack.Corner
        pixel_size = image_stack.PixelSize
        slice_positions = getattr(image_stack, "SlicePositions", None)
        nr_pixels = image_stack.NrPixels

        nx = int(nr_pixels.x)
        ny = int(nr_pixels.y)
        nz = int(len(slice_positions)) if slice_positions is not None else None

        pd = image_stack.PixelData

        def _bytes_to_slice_array(buf, rows, cols):
            for dt in (np.int16, np.uint16):
                try:
                    arr = np.frombuffer(buf, dtype=dt)
                    if arr.size == rows * cols:
                        return arr.reshape((rows, cols)).astype(np.float32)
                except Exception:
                    continue
            raise RuntimeError("Unable to interpret bytes slice as int16/uint16 of expected shape")

        # Case A: already ndarray (nz,ny,nx)
        if isinstance(pd, np.ndarray) and pd.ndim == 3:
            img = pd.astype(np.float32)
            nz, ny, nx = img.shape
        else:
            arr_like = np.asarray(pd)
            if arr_like.dtype == object and arr_like.ndim == 1:
                if nz is None:
                    nz = int(arr_like.size)
                slices = []
                for i, s in enumerate(arr_like):
                    if isinstance(s, (bytes, bytearray)):
                        slice_arr = _bytes_to_slice_array(s, ny, nx)
                    else:
                        sarr = np.asarray(s).ravel()
                        if sarr.size == ny * nx:
                            slice_arr = sarr.reshape((ny, nx)).astype(np.float32)
                        elif sarr.size == 1 and isinstance(sarr[0], (bytes, bytearray)):
                            slice_arr = _bytes_to_slice_array(sarr[0], ny, nx)
                        else:
                            raise RuntimeError(f"Cannot interpret PixelData slice {i}; length {sarr.size}")
                    slices.append(slice_arr)
                img = np.stack(slices, axis=0)
            else:
                # flat numeric array or bytes
                if isinstance(pd, (bytes, bytearray)):
                    success = False
                    for dt in (np.int16, np.uint16):
                        arr = np.frombuffer(pd, dtype=dt)
                        if nz is None and (nx * ny) > 0 and arr.size % (nx * ny) == 0:
                            nz = arr.size // (nx * ny)
                        if arr.size == nx * ny * nz:
                            img = arr.reshape((nz, ny, nx)).astype(np.float32)
                            success = True
                            break
                    if not success:
                        raise RuntimeError(f"PixelData length mismatch: expected {nx*ny*(nz or '?')}, got {arr.size}")
                else:
                    flat = np.asarray(pd).ravel()
                    if nz is None:
                        if nx * ny == 0:
                            raise RuntimeError("Cannot infer slice count; NrPixels missing")
                        nz = int(flat.size // (nx * ny))
                    if flat.size != nx * ny * nz:
                        # try view bytes->int16 if uint8 array doubled
                        if flat.dtype == np.uint8 and flat.size == 2 * nx * ny * nz:
                            flat16 = flat.view(np.int16)
                            img = flat16.reshape((nz, ny, nx)).astype(np.float32)
                        else:
                            raise RuntimeError(f"PixelData length mismatch: expected {nx*ny*nz}, got {flat.size}")
                    else:
                        img = flat.reshape((nz, ny, nx)).astype(np.float32)

        # apply stored->HU conversion if present (best-effort)
        conv = getattr(image_stack, "ConversionParameters", None)
        if conv is not None:
            slope = getattr(conv, "RescaleSlope", None)
            intercept = getattr(conv, "RescaleIntercept", None)
            if slope is None: slope = 1.0
            if intercept is None: intercept = 0.0
            img = img * float(slope) + float(intercept)
        else:
            img = img.astype(np.float32)

        # infer voxel sizes: PixelSize.x/y appear to be in cm already for you
        vx_x = float(pixel_size.x)
        vx_y = float(pixel_size.y)
        if slice_positions is not None and len(slice_positions) > 1:
            vz = float(np.mean(np.abs(np.diff(slice_positions.astype(float)))))
        else:
            vz = (vx_x + vx_y) / 2.0

        # ----- sentinel detection & replacement -----
        min_val = float(img.min())
        total_vox = img.size
        min_count = int((img == min_val).sum())
        min_frac = min_count / total_vox if total_vox else 0.0

        SENTINEL_THRESHOLD = -2000.0
        MIN_FRACTION_FOR_SENTINEL = 1e-4  # 0.01%

        if min_val < SENTINEL_THRESHOLD and min_frac >= MIN_FRACTION_FOR_SENTINEL:
            AIR_HU = -1024.0
            # replace sentinel values (likely -8192) with air
            img[img == min_val] = AIR_HU

        # clamp to sensible HU range
        img = np.clip(img, -2000.0, 30000.0)

        corner_cm = (float(corner.x), float(corner.y), float(corner.z))
        voxel_cm = (vx_x, vx_y, vz)
        nr_vox = (int(nx), int(ny), int(nz))
        return img, corner_cm, voxel_cm, nr_vox

    # ---------- rasterize ROI to boolean mask and slices ----------
    @classmethod
    def _rasterize_roi_and_slices(cls, roi, image_stack, margin_voxels=1, coverage_threshold=0):
        """If roi is None -> return full-image mask/slices. Otherwise use voxelizer."""
        img_full, corner_cm, voxel_cm, nrvox = cls.extract_image_array_from_stack(image_stack)
        img_corner_x, img_corner_y, img_corner_z = corner_cm
        vx_x, vx_y, vz = voxel_cm
        #nx_img, ny_img, nz_img = nrvox[0], nrvox[1], nrvox[2]

        if roi is None:
            full_mask = np.ones_like(img_full, dtype=bool)
            slices = (slice(0, img_full.shape[0]), slice(0, img_full.shape[1]), slice(0, img_full.shape[2]))
            return full_mask, slices

        bb = roi.GetBoundingBox()
        minp, maxp = bb[0], bb[1]

        min_x = minp.x - margin_voxels * vx_x
        min_y = minp.y - margin_voxels * vx_y
        min_z = minp.z - margin_voxels * vz
        max_x = maxp.x + margin_voxels * vx_x
        max_y = maxp.y + margin_voxels * vx_y
        max_z = maxp.z + margin_voxels * vz

        snap_x = img_corner_x + floor((min_x - img_corner_x) / vx_x) * vx_x
        snap_y = img_corner_y + floor((min_y - img_corner_y) / vx_y) * vx_y
        snap_z = img_corner_z + floor((min_z - img_corner_z) / vz) * vz

        nx = max(1, int(ceil((max_x - snap_x) / vx_x))) + 1
        ny = max(1, int(ceil((max_y - snap_y) / vx_y))) + 1
        nz = max(1, int(ceil((max_z - snap_z) / vz))) + 1

        corner = {"x": snap_x, "y": snap_y, "z": snap_z}
        voxsize = {"x": vx_x, "y": vx_y, "z": vz}
        nvox = {"x": nx, "y": ny, "z": nz}

        bytes_1d = roi.GetRoiGeometryAsVoxels(Corner=corner, VoxelSize=voxsize, NrVoxels=nvox)
        mask_bool = cls._bytes_to_bool_mask(bytes_1d, nx, ny, nz, thresh=coverage_threshold)

        z0 = int(round((snap_z - img_corner_z) / vz))
        y0 = int(round((snap_y - img_corner_y) / vx_y))
        x0 = int(round((snap_x - img_corner_x) / vx_x))
        slices = (slice(z0, z0 + nz), slice(y0, y0 + ny), slice(x0, x0 + nx))
        return mask_bool, slices

    # ---------- combine small ROIs into large-crop coords ----------
    @classmethod
    def _combine_small_rois_into_large_crop(cls, small_rois: List, image_stack, large_slices: Tuple[slice, slice, slice], coverage_threshold=0, margin_voxels=1):
        zsl, ysl, xsl = large_slices
        large_shape = (zsl.stop - zsl.start, ysl.stop - ysl.start, xsl.stop - xsl.start)
        combined = np.zeros(large_shape, dtype=bool)
        if not small_rois:
            return combined
        for r in small_rois:
            small_mask, small_slices = cls._rasterize_roi_and_slices(r, image_stack, margin_voxels=margin_voxels, coverage_threshold=coverage_threshold)
            sz_sl, sy_sl, sx_sl = small_slices
            iz0 = max(zsl.start, sz_sl.start); iz1 = min(zsl.stop, sz_sl.stop)
            iy0 = max(ysl.start, sy_sl.start); iy1 = min(ysl.stop, sy_sl.stop)
            ix0 = max(xsl.start, sx_sl.start); ix1 = min(xsl.stop, sx_sl.stop)
            if iz0 >= iz1 or iy0 >= iy1 or ix0 >= ix1:
                continue
            comb_z0 = iz0 - zsl.start; comb_z1 = comb_z0 + (iz1 - iz0)
            comb_y0 = iy0 - ysl.start; comb_y1 = comb_y0 + (iy1 - iy0)
            comb_x0 = ix0 - xsl.start; comb_x1 = comb_x0 + (ix1 - ix0)
            small_z0 = iz0 - sz_sl.start; small_z1 = small_z0 + (iz1 - iz0)
            small_y0 = iy0 - sy_sl.start; small_y1 = small_y0 + (iy1 - iy0)
            small_x0 = ix0 - sx_sl.start; small_x1 = small_x0 + (ix1 - ix0)
            combined[comb_z0:comb_z1, comb_y0:comb_y1, comb_x0:comb_x1] |= small_mask[small_z0:small_z1, small_y0:small_y1, small_x0:small_x1]
        return combined
    
    
    @classmethod
    def detect_and_segment(cls, RoiOfInterest, ListOfOverrides: Optional[List], ImageStack, GradientThreshold: float, DownSampleFactor: int = 1, CoverageThreshold: int = 0, UpperThreshold: Optional[float] = None, LowerThreshold: Optional[float] = None, return_points: bool = False, return_mask=False, z_margin_mm: float = 5.0):   
        """
        Detect and segment image artefacts within a specified ROI from a DICOM image stack.
    
        This function performs gradient-based and/or threshold-based detection of artefacts
        within a region of interest (ROI), optionally excluding smaller override ROIs.
        The detected voxels are returned either as a count, a binary mask, or a list of
        physical coordinates.
    
        The image is cropped twice:
            1) To a large ROI bounding box (with margin)
            2) Further in z-direction based on detected artefacts (with configurable margin)
    
        The returned cropped image and mask are therefore defined in a reduced coordinate
        system, and must be accompanied by the corresponding cropped image origin
        (`corner_crop_cm`) for correct spatial interpretation.
    
        Parameters
        ----------
        RoiOfInterest : object
            ROI defining the primary region where artefacts should be detected.
        ListOfOverrides : list or None
            List of small ROIs whose regions should be excluded from detection.
        ImageStack : object
            DICOM image stack or equivalent data structure.
        GradientThreshold : float
            Threshold for gradient magnitude used in artefact detection.
        DownSampleFactor : int, optional
            Factor for isotropic downsampling prior to detection (default=1).
        CoverageThreshold : int, optional
            Minimum voxel coverage required when rasterizing ROIs (default=0).
        UpperThreshold : float, optional
            Upper intensity threshold for detection.
        LowerThreshold : float, optional
            Lower intensity threshold for detection.
        return_points : bool, optional
            If True, return detected voxel coordinates in physical space.
        return_mask : bool, optional
            If True, return a binary detection mask and cropped image.
        z_margin_mm : float, optional
            Margin (in mm) added in z-direction around detected artefacts.
    
        Returns
        -------
        uncovered_count : int
            Number of detected artefact voxels not covered by override ROIs.
    
        If return_mask is True:
            uncovered_mask_crop : ndarray (bool)
                Binary mask of detected artefacts in the cropped image space.
            ct_crop_crop : ndarray
                Cropped image volume containing artefacts.
            corner_crop_cm : tuple of float
                Physical origin (x, y, z in cm) of the cropped image.
    
        If return_points is True:
            points : list
                List of detected voxel coordinates in DICOM physical space (cm).
    
        Notes
        -----
        - The returned mask and image are cropped volumes with their own origin.
        - Use `corner_crop_cm` and `voxel_cm` to convert indices to physical coordinates.
        - Detection is performed on a downsampled grid (if enabled) and mapped back.
        """
        
        #1) rasterize large ROI (or full image)
        large_mask, large_slices = cls._rasterize_roi_and_slices(RoiOfInterest, ImageStack, margin_voxels=1, coverage_threshold=CoverageThreshold)
        
        #2) get full image & geometry
        img_full, corner_cm, voxel_cm, _ = cls.extract_image_array_from_stack(ImageStack)
        vx_cm, vy_cm, vz_cm = voxel_cm
        nz_full = img_full.shape[0]
        
        #3) crop to large_slices
        ct_crop = img_full[large_slices]
        mask_crop = large_mask
        
        #4) downsample
        ds = max(1, int(DownSampleFactor))
        img_ds = ct_crop[::ds, ::ds, ::ds]
        mask_ds = mask_crop[::ds, ::ds, ::ds]
        print("Voxel_cm", voxel_cm)
        
        #5.1) compute gradient magnitude, normalized
        gx = sobel(img_ds, axis=0, mode='nearest') / (ds*voxel_cm[0])
        gy = sobel(img_ds, axis=1, mode='nearest') / (ds*voxel_cm[1])
        gz = sobel(img_ds, axis=2, mode='nearest') / (ds*voxel_cm[2])
        grad_mag = np.sqrt(gx * gx + gy * gy + gz * gz)
        
        #5.2) detect voxels by intensity thresholds
        threshold_mask_ds = None
        if (UpperThreshold is not None) or (LowerThreshold is not None):
            thr_mask = np.zeros_like(img_ds, dtype=bool) #build boolean mask for threshold violations, but only inside the ROI mask
            if UpperThreshold is not None: thr_mask |= (img_ds > float(UpperThreshold))
            if LowerThreshold is not None: thr_mask |= (img_ds < float(LowerThreshold))
            # respect the ROI mask (only consider thresholds inside ROI)
            threshold_mask_ds = thr_mask & mask_ds
        else:
            # no threshold detection requested
            threshold_mask_ds = np.zeros_like(mask_ds, dtype=bool)
        
        #6) combine small overrides into large crop coords and downsample the combined small mask
        combined_small = cls._combine_small_rois_into_large_crop(ListOfOverrides or [], ImageStack, large_slices, coverage_threshold=CoverageThreshold, margin_voxels=1)
        combined_small_ds = combined_small[::ds, ::ds, ::ds] if ds > 1 else combined_small
        
        #7) high-gradient voxels inside the ROI
        high_voxels_ds = (grad_mag > GradientThreshold) & mask_ds
        merged_detection_ds = high_voxels_ds | threshold_mask_ds
        uncovered_ds = merged_detection_ds & (~combined_small_ds)
        uncovered_count = int(uncovered_ds.sum())

        if not (return_points or return_mask):
            return uncovered_count
        elif return_mask:
            if uncovered_count == 0: return 0, uncovered_ds, ct_crop
            
            #8) find z-bounds of uncovered voxels
            zs, ys, xs = np.nonzero(uncovered_ds) #find nonzero z indices in downsampled uncovered mask
            if zs.size == 0: #nothing found -> return
                return uncovered_count, uncovered_ds, ct_crop
            z0_large = large_slices[0].start #map downsampled z indices
            y0_large = large_slices[1].start
            x0_large = large_slices[2].start
            zs_full = z0_large + (zs * ds)
            min_z_full = int(int(zs_full.min())) #determine min and max z in full-image coordinates
            max_z_full = int(int(zs_full.max()))
            margin_cm = float(z_margin_mm) / 10.0   # apply margin, mm -> cm
            margin_vox_full = int(ceil(margin_cm / vz_cm))
            zslice_start  = max(0, min_z_full - margin_vox_full)
            zslice_stop  = min(nz_full - 1, max_z_full + margin_vox_full) + 1
            
            #9) build cropped CT and uncovered mask
            rel_z0 = max(0, zslice_start - z0_large)
            rel_z1 = min(ct_crop.shape[0], rel_z0 + (zslice_stop - zslice_start))
            ct_crop_crop = ct_crop[rel_z0:rel_z1, :, :]
            ds_rel_z0 = max(0, int(floor(rel_z0 / ds)))
            ds_rel_z1 = min(uncovered_ds.shape[0], int(ceil(rel_z1 / ds)))
            uncovered_ds_crop = uncovered_ds[ds_rel_z0:ds_rel_z1, :, :]
            
            #10) Rebuild new cropped corner
            z0_total = z0_large + rel_z0
            corner_crop_cm = (
                corner_cm[0] + x0_large * voxel_cm[0],  # x
                corner_cm[1] + y0_large * voxel_cm[1],  # y
                corner_cm[2] + z0_total * voxel_cm[2],  # z
            )
            
            return uncovered_count, uncovered_ds_crop, ct_crop_crop, corner_crop_cm
            
        else:
            # produce point list in full-image DICOM coords (cm)
            points = []
            img_corner_x, img_corner_y, img_corner_z = corner_cm
            
            zs, ys, xs = np.nonzero(uncovered_ds)
            for z, y, x in zip(zs, ys, xs):
                z_full = large_slices[0].start + int(z * ds)
                y_full = large_slices[1].start + int(y * ds)
                x_full = large_slices[2].start + int(x * ds)
                pt = {"x": img_corner_x + x_full * vx_cm,
                      "y": img_corner_y + y_full * vy_cm,
                      "z": img_corner_z + z_full * vz_cm}
                points.append([pt])  # wrap to match CreateRoiFromPoints format
    
            return uncovered_count, points
    
    #Render images    
    def _volume_bbox(
            mask: np.ndarray, 
            margin: int = 10, 
            pixel_spacing: Optional[Tuple[float, float]] = None, 
            min_size_cm: Optional[float] = None):
        
        """
        Compute a 2D bounding box (y, x) covering all non-zero voxels in a 3D mask.
    
        The bounding box is expanded by a fixed margin and can optionally enforce a
        minimum physical size and square aspect ratio. The resulting bounding box is
        intended for consistent cropping of all slices in a volume.
    
        Parameters
        ----------
        mask : ndarray (bool)
            3D binary mask (z, y, x).
        margin : int, optional
            Number of pixels to expand the bounding box in all directions.
        pixel_spacing : tuple of float, optional
            Pixel spacing in cm (dy, dx). Required if `min_size_cm` is set.
        min_size_cm : float, optional
            Minimum size of the bounding box in cm. If provided, the box will be
            expanded to ensure at least this size in both axes.
    
        Returns
        -------
        tuple of slices or None
            (yslice, xslice) defining the bounding box. Returns None if mask is empty.
    
        Notes
        -----
        - The bounding box is computed globally across all slices.
        - The result is square (equal width and height) for consistent visualization.
        - If expansion exceeds image boundaries, the box is clamped.
        """

        coords = np.argwhere(mask)
        if coords.size == 0:
            return None
    
        _, y, x = coords.T
        y1, y2 = y.min(), y.max()
        x1, x2 = x.min(), x.max()
    
        #Add margin
        y1 -= margin
        y2 += margin
        x1 -= margin
        x2 += margin
    
        #Apply minimum size if both are given
        if pixel_spacing is not None and min_size_cm is not None:
            dy, dx = pixel_spacing  # cm per pixel
    
            min_y = int(min_size_cm / dy)
            min_x = int(min_size_cm / dx)
    
            h = y2 - y1 + 1
            w = x2 - x1 + 1
    
            if h < min_y:
                extra = (min_y - h) // 2
                y1 -= extra
                y2 += extra
    
            if w < min_x:
                extra = (min_x - w) // 2
                x1 -= extra
                x2 += extra
        
        # Make bbox square
        h = y2 - y1 + 1
        w = x2 - x1 + 1
        
        if h != w:
            if h > w:
                diff = h - w
                x1 -= diff // 2
                x2 += diff - diff // 2
            else:
                diff = w - h
                y1 -= diff // 2
                y2 += diff - diff // 2
    
        # Clamp to bounds
        y1 = max(0, y1)
        y2 = min(mask.shape[1] - 1, y2)
        x1 = max(0, x1)
        x2 = min(mask.shape[2] - 1, x2)
    
        return slice(y1, y2 + 1), slice(x1, x2 + 1)

    
    def _save_overlay(
            img_slice, mask_slice, cmap="gray",
            vmin=None, vmax=None,
            overlay_color="red", alpha=0.5,
            output_size=(384, 384),
            bbox=None, z_pos_cm = None):
        """
        Render a single 2D image slice with an overlay mask.
        This function creates a matplotlib Figure showing a grayscale image slice
        with a semi-transparent binary mask overlay. It optionally crops the image
        to a region of interest, controls output resolution, and annotates the
        slice with its physical z-position.
    
        Parameters
        ----------
        img_slice : ndarray
            2D image slice (y, x).
        mask_slice : ndarray (bool)
            2D binary mask corresponding to the image slice.
        cmap : str, optional
            Colormap used for the base image (default="gray").
        vmin : float, optional
            Minimum intensity value for display scaling.
        vmax : float, optional
            Maximum intensity value for display scaling.
        overlay_color : str, optional
            Color used for the mask overlay (default="red").
        alpha : float, optional
            Transparency of the overlay (range 0–1).
        output_size : tuple of int, optional
            Output image size in pixels as (height, width). The actual rendered
            resolution is determined via figure size and DPI.
        bbox : tuple of slices, optional
            Precomputed (yslice, xslice) used to crop both the image and mask.
        z_pos_cm : float, optional
            Physical z-position of the slice in cm. If provided, it is displayed
            as text on the image.
    
        Returns
        -------
        matplotlib.figure.Figure
            Figure object containing the rendered overlay image.
        """

        
        # Compute bounding box and crop
        if bbox is not None:
            ysl, xsl = bbox
            img_slice = img_slice[ysl, xsl]
            mask_slice = mask_slice[ysl, xsl]
                
        #Control output resolution via figure size
        dpi = 150
        fig_w = output_size[1] / dpi
        fig_h = output_size[0] / dpi
        fig = Figure(figsize=(fig_w, fig_h), dpi=dpi)

        ax = fig.add_subplot(111)
        
        # Optional text with slice number
        if z_pos_cm is not None:
            ax.text(0.02, 0.98, f"z = {z_pos_cm:.2f} cm",
                color="yellow", fontsize=10,
                ha="left", va="top", transform=ax.transAxes,
                bbox=dict(facecolor='black', alpha=0.5, pad=2))
        
        # Resize and render
        ax.imshow(img_slice, cmap=cmap, vmin=vmin, vmax=vmax, interpolation='nearest')
        overlay_cmap = ListedColormap([overlay_color])
        ax.imshow(np.ma.masked_where(~mask_slice, mask_slice),cmap=overlay_cmap, alpha=alpha, interpolation='nearest')
    
        ax.axis('off')
        fig.subplots_adjust(left=0, right=1, bottom=0, top=1)
        return fig
    
    def save_overlay_slices(
            progressbar, image: np.ndarray, mask: np.ndarray, 
            slices: Optional[Tuple[slice, slice, slice]] = None, slice_index: Optional[int] = None, slice_range: Optional[Iterable[int]] = None, 
            cmap: str = "gray", vmin: Optional[float] = None, vmax: Optional[float] = None, 
            overlay_color: str = "red", alpha: float = 0.5, show_progress: bool = True, skip_empty: bool = False,
            voxel_size: Optional[Tuple[float, float, float]] = None, corner_pos: Optional[Tuple[float, float, float]] = None,
            minimum_detection_threshold: int = 0) -> list:
        
        """
        Generate overlay images for selected slices of a 3D image volume.
    
        This function iterates over specified slice indices and creates rendered
        figures showing the image with an overlay mask. It supports cropping,
        progress reporting, filtering of small detections, and optional
        slice-position annotation.
    
        Parameters
        ----------
        progressbar : object
            Progress bar instance with an `update(steps, step)` method.
        image : ndarray
            3D image array (z, y, x).
        mask : ndarray
            3D binary mask of same shape as `image`, or a cropped mask.
        slices : tuple of slices, optional
            Slices defining where a cropped mask fits into the full image.
        slice_index : int, optional
            Single slice index to render.
        slice_range : iterable of int, optional
            Range of slice indices to render.
        cmap, vmin, vmax, overlay_color, alpha :
            Visualization parameters (passed to `_save_overlay`).
        show_progress : bool, optional
            Whether to update the progress bar.
    
        Returns
        -------
        list of matplotlib.figure.Figure
            List of rendered overlay figures for each selected slice.
    
        Notes
        -----
        - A global bounding box is typically used to ensure consistent zoom across slices.
        - The mask is expanded to full image size if `slices` is provided.
        - Output figures can be displayed, saved, or passed to a viewer.
        """

        if slices is not None:
            full_mask = np.zeros_like(image, dtype=bool)
            zsl, ysl, xsl = slices
            full_mask[zsl, ysl, xsl] = mask
        else:
            if mask.shape != image.shape:
                raise ValueError("Mask shape must equal image shape if no slices provided.")
            full_mask = mask
            
        nz = image.shape[0]
        
        # Decide slice indices to save
        if slice_index is not None:
            indices = [int(slice_index)]
        elif slice_range is not None:
            indices = [int(i) for i in slice_range]
        else:
            indices = list(range(nz))
            
        # Clip indices
        indices = [i for i in indices if 0 <= i < nz]
        rendered_images = []
        
        #Crop
        bbox = ArtefactDetect._volume_bbox(
            full_mask, margin=10, 
            pixel_spacing=(voxel_size[1], voxel_size[0]),  # y, x
            min_size_cm=5)
        
        #Compute slice with highest detection
        detection_counts = np.sum(full_mask, axis=(1, 2))
        max_slice_detections = int(np.max(detection_counts)) #max detections in a single slice (of index = index)
        kept_index = 0
        kept_slices = []
        
        #Render and return images
        for z in indices:
            img_slice = image[z, :, :]
            mask_slice = full_mask[z, :, :]
            voxel_count = detection_counts[z]
            
            if (skip_empty and not np.any(mask_slice)) or voxel_count < minimum_detection_threshold:
                continue

            z_pos_cm = corner_pos[2] + z * voxel_size[2]

            new_image = ArtefactDetect._save_overlay(img_slice, mask_slice, cmap=cmap, vmin=vmin, vmax=vmax, 
                                                     overlay_color=overlay_color, alpha=alpha, bbox=bbox, z_pos_cm=z_pos_cm)
            rendered_images.append(new_image)
            
            kept_slices.append(z)
            kept_index += 1
        
        #Calculate best slice of exported images
        if kept_slices:
            best_index = max(
                range(len(kept_slices)),
                key=lambda i: detection_counts[kept_slices[i]]
            )
        else:
            best_index = 0

        return rendered_images, best_index, max_slice_detections

    
    
    ####################################

def create_patient_views(parent: tk.Widget, scale_function: Settings.scale,
                         bodys1: List[int | float],
                         targets1: List[List[int | float]],
                         others1: List[List[int | float]],
                         bodys2: List[int | float],
                         targets2: List[List[int | float]],
                         others2: List[List[int | float]],
                         bodys3: List[int | float],
                         targets3: List[List[int | float]],
                         others3: List[List[int | float]],
                         angles: List[List[int | float]],
                         canvas_size: int = 300,) -> tuple[tk.Canvas, tk.Canvas]:
    
    reference_size = 400  # total model width
    c_scale = scale_function(canvas_size) / reference_size
    
    # ------------------------------------------------------------------
    # Utilities
    # ------------------------------------------------------------------
    
    def get_parent_bg(widget: tk.Widget) -> str:
        try:
            return widget.cget("bg")
        except Exception:
            return "white"
    
    #Convert anatomical coordinates (origin at center, +Y up) to Tkinter canvas coordinates (origin top-left, +Y down).
    def anatomical_to_canvas(x: int | float, y: int | float, center: float, c_scale: float) -> tuple[float, float]:
        return center + (x*c_scale), center - (y*c_scale)
    
    def draw_ellipse(canvas: tk.Canvas, data, center: float, c_scale: float, default_color: str = "white"):
        x, y, w, h = data[:4]
        if len(data) >= 5 and isinstance(data[4], str): #if a color is predetermined
            color = data[4]
        else:
            color = default_color
        cx, cy = anatomical_to_canvas(x, y, center, c_scale)
        w = w*c_scale
        h = h*c_scale
        item_id = canvas.create_oval(cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2, fill=color, outline="black", width=0)
        return item_id
    
    def draw_beams(canvas: tk.Canvas,origin: List[int | float], angle_list: List[List[int | float]], view: str, center: float, length: float = 1000*c_scale):
        if len(origin) > 4:
            ox, oy, _, _, _ = origin
        else:
            ox, oy, _, _ = origin
        origin_x, origin_y = anatomical_to_canvas(ox, oy, center, c_scale)
        
        for xy_rot, couch_rot in angle_list:
            G = radians(xy_rot)
            C = radians(couch_rot)
            dx3 = length * sin(G) * cos(C)
            dy3 = length * cos(G)
            dz3 = length * -sin(G) * sin(C)
            if view == "axial":
                dx = dx3
                dy = dy3
            elif view == "sagittal":
                dx = dy3
                dy = dz3
            elif view == "coronal":
                dx = dx3
                dy = dz3
            else:
                return
            
            if couch_rot == 0 or couch_rot is None:
                canvas.create_line(origin_x, origin_y, origin_x + dx, origin_y - dy, fill="yellow", width=2)
            else:
                canvas.create_line(origin_x, origin_y, origin_x + dx, origin_y - dy, fill="purple", width=2)
            
    # ------------------------------------------------------------------
    # Canvas Setup
    # ------------------------------------------------------------------
    
    parent.grid_rowconfigure(0, weight=0)
    parent.grid_rowconfigure(1, weight=0)
    parent.grid_rowconfigure(2, weight=0)
    parent.grid_rowconfigure(3, weight=0)
    parent.grid_rowconfigure(4, weight=0)
    parent.grid_rowconfigure(5, weight=0)
    parent.grid_columnconfigure(0, weight=0)
    
    bg = get_parent_bg(parent)
    center = canvas_size / 2
    
    ttk.Label(parent, text="Axial preview", style="Header1.TLabel").grid(row=0, column=0, padx=scale_function(5), pady=scale_function(5), sticky="nw")
    axial_frame = tk.Frame(parent, bg="white", bd=0)
    axial_frame.grid(row=1, column=0, pady=scale_function(5), sticky="nw")
    axial_canvas = tk.Canvas(axial_frame, width=canvas_size, height=canvas_size, bg=bg, bd=2, relief="solid", highlightthickness=0)
    axial_canvas.grid(row=0, column=0, sticky="nw")
    ttk.Label(parent, text="Sagital preview", style="Header1.TLabel").grid(row=2, column=0, padx=scale_function(5), pady=scale_function(5), sticky="nw")
    sagittal_frame = tk.Frame(parent, bg="white", bd=0)
    sagittal_frame.grid(row=3, column=0, pady=scale_function(5), sticky="nw")
    sagittal_canvas = tk.Canvas(sagittal_frame, width=canvas_size, height=canvas_size, bg=bg, bd=2, relief="solid", highlightthickness=0)
    sagittal_canvas.grid(row=0, column=0, sticky="nw")
    ttk.Label(parent, text="Coronal preview", style="Header1.TLabel").grid(row=4, column=0, padx=scale_function(5), pady=scale_function(5), sticky="nw")
    coronal_frame = tk.Frame(parent, bg="white", bd=0)
    coronal_frame.grid(row=5, column=0, pady=scale_function(5), sticky="nw")
    coronal_canvas = tk.Canvas(coronal_frame, width=canvas_size, height=canvas_size, bg=bg, bd=2, relief="solid", highlightthickness=0)
    coronal_canvas.grid(row=0, column=0, sticky="nw")
    
    #Axial
    target_ids = []
    for body in bodys1:
        draw_ellipse(axial_canvas, body, center, c_scale, "light gray")
    for structure in others1:
        draw_ellipse(axial_canvas, structure, center, c_scale, bg)
    for target in targets1:
        item_id = draw_ellipse(axial_canvas, target, center, c_scale, "red")
        target_ids.append(item_id)
    if targets1:
        axial_canvas.tag_raise(target_ids[0])
        draw_beams(axial_canvas, targets1[0], angles, "axial", center)
    
    #Sagittal
    target_ids = []
    for body in bodys2:
        draw_ellipse(sagittal_canvas, body, center, c_scale, "light gray")
    for structure in others2:
        draw_ellipse(sagittal_canvas, structure, center, c_scale, bg)
    for target in targets2:
        item_id = draw_ellipse(sagittal_canvas, target, center, c_scale, "red")
        target_ids.append(item_id)
    if targets2:
        sagittal_canvas.tag_raise(target_ids[0])
        draw_beams(sagittal_canvas, targets2[0], angles, "sagittal", center)
    
    #Coronal
    target_ids = []
    for body in bodys3:
        draw_ellipse(coronal_canvas, body, center, c_scale, "light gray")
    for structure in others3:
        draw_ellipse(coronal_canvas, structure, center, c_scale, bg)
    for target in targets3:
        item_id = draw_ellipse(coronal_canvas, target, center, c_scale, "red")
        target_ids.append(item_id)
    if targets3:
        coronal_canvas.tag_raise(target_ids[0])
        draw_beams(coronal_canvas, targets3[0], angles, "coronal", center)
    

#This class is used for import and exports with raystation
class DicomImportExportModule:
    def __init__(self, progressbar: StepProgressBar):
        self.progressbar = progressbar
        self.patient_db = cc.get_current('PatientDB')
    
    def importer(self, main_frame, extra_frame, settings, colors):
        self.main_frame = main_frame
        self.extra_frame = extra_frame
        self.extra_frame.grid_propagate(False)
        self.extra_frame.grid_rowconfigure(0, weight=0)
        self.extra_frame.grid_rowconfigure(1, weight=1)
        self.extra_frame.grid_columnconfigure(0, weight=1)
        self.settings = settings
        self.colors = colors
        self.scale = settings.scale
        
        #Clear
        for widget in list(self.main_frame.winfo_children())+list(extra_frame.winfo_children()):
            widget.destroy()
        
        #Variables
        self.current_folder = self.settings.raystation_imports_folder
        self.import_mode = tk.StringVar(value="new" if rs_case == "" else "current")
        self.table_rows = []
        self.search_thread = None
        self.result_queue = queue.Queue()
        
        self._build_main_ui()
        self._build_treeview()
        self._populate_treeview()
        
    def _build_main_ui(self):
        pad = self.scale(5)
        ttk.Label(self.main_frame, text="Import DICOM", style="Header1.TLabel").grid(row=0, column=0, padx=pad, pady=pad, sticky="w")
        self.main_frame.grid_rowconfigure(2, weight=1)
        self.imports_frame = tk.Frame(self.main_frame, bg=self.colors.contentinterior_background) 
        self.imports_frame.grid(row=1, column=0, sticky="ew", padx=pad, pady=pad)
        self.imports_frame.grid_columnconfigure(0, weight=1)
        self.folder_frame = tk.Frame(self.imports_frame, bg=self.colors.contentinterior_background) 
        self.folder_frame.grid(row=0, column=0, sticky="ew", padx=pad, pady=pad)
        ttk.Label(self.folder_frame, text="Selected folder", style="ContentInterior.TLabel").pack(side="left")
        self.folder_entry = ttk.Entry(self.folder_frame, style="Entry1.TEntry", width=self.scale(60))
        self.folder_entry.pack(side="left", padx=pad)
        self.folder_entry.insert(0, self.current_folder)
        ttk.Button(self.folder_frame, style="Standard.TButton", text="Browse", command=self._browse_folder, width=pad*2).pack(side="left")
        ttk.Button(self.folder_frame, style="Standard.TButton", text="Up", command=self._folder_up, width=pad).pack(side="left")
        self.mode_frame = tk.Frame(self.imports_frame, bg=self.colors.contentinterior_background) 
        self.mode_frame.grid(row=1, column=0, sticky="w", padx=pad, pady=pad)
        tk.Radiobutton(self.mode_frame,text="Import as new patient",variable=self.import_mode,value="new", font=("Helvetica", self.scale(12), "bold"), bg=self.colors.contentinterior_background, fg=self.colors.contentinterior_foreground).pack(side="left", padx=pad)
        tk.Radiobutton(self.mode_frame,text="Import to current patient",variable=self.import_mode,value="current", font=("Helvetica", self.scale(12), "bold"), bg=self.colors.contentinterior_background, fg=self.colors.contentinterior_foreground).pack(side="left", padx=pad)
        ttk.Separator(self.imports_frame, orient="horizontal", style="InternalSeparator.TSeparator").grid(row=2, column=0, sticky="ew")
        self.buttons_frame = tk.Frame(self.imports_frame, bg=self.colors.contentinterior_background) 
        self.buttons_frame.grid(row=3, column=0, sticky="ew", padx=pad, pady=pad)
        self.buttons_frame.grid_columnconfigure(1, weight=1)
        self.search_button = ttk.Button(self.buttons_frame, style="Warning.TButton", text="Load selected folder", command=self._start_search_thread)
        self.search_button.grid(row=0, column=2, pady=pad, sticky="w")
        self._build_table_area()
        self.import_button = ttk.Button(self.buttons_frame, style="Start.TButton", text="Import loaded folder", command=self._start_import, state="disabled")
        self.import_button.grid(row=0, column=3, pady=pad, sticky="w")
    
    def _build_treeview(self):
        def _on_single_click(event):
            self._on_tree_select(event, enter_folder=False)
        def _on_double_click(event):
            self._on_tree_select(event, enter_folder=True)
        ttk.Label(self.extra_frame, text="Folder contents", style="Header1.TLabel").grid(row=0, column=0,sticky="nw", padx=self.scale(5), pady=self.scale(5))
        container = tk.Frame(self.extra_frame)
        container.grid(row=1,column=0, sticky="nsew", padx=5, pady=5)
        container.grid_rowconfigure(0, weight=1)
        container.grid_columnconfigure(0, weight=1)
        self.tree = ttk.Treeview(container, columns=("Type"), show="tree headings", style="Dark.Treeview")
        self.tree.heading("#0", text="Name")
        self.tree.column("#0", width=180, anchor="w")
        self.tree.heading("Type", text="Type")
        self.tree.column("Type", width=80, anchor="center")
        scrollbar = ttk.Scrollbar(container,orient="vertical",command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        self._single_click_after = None
        self.tree.bind("<Button-1>", self._handle_single_click)
        self.tree.bind("<Double-1>", self._handle_double_click)
        
    def _build_table_area(self):
        pad = self.scale(5)
        self.table_container = tk.Frame(self.main_frame, bg=self.colors.contentinterior_background) 
        self.table_container.grid(row=2, column=0, sticky="nsew", padx=pad, pady=pad)
        self.table_container.grid_columnconfigure(0, weight=1)
        self.table_container.grid_rowconfigure(2, weight=1)
        self.header_frame = tk.Frame(self.table_container, bg=self.colors.contentinterior_background)
        self.header_frame.grid(row=0, column=0, sticky="ew", padx=pad, pady=pad)
        self.header_frame.grid_columnconfigure(0, weight=1)
        self.header_frame.grid_columnconfigure(1, weight=3)
        self.header_frame.grid_columnconfigure(2, weight=1)
        self.header_frame.grid_columnconfigure(3, weight=1)
        
        ttk.Label(self.header_frame, text="Import", style="ContentInteriorHeader.TLabel").grid(row=0, column=0, sticky="e", padx=pad)
        ttk.Label(self.header_frame, text="Series Description", style="ContentInteriorHeader.TLabel").grid(row=0, column=1, sticky="w", padx=pad)
        ttk.Label(self.header_frame, text="Modality", style="ContentInteriorHeader.TLabel").grid(row=0, column=2, sticky="w", padx=pad)
        ttk.Label(self.header_frame, text="Operation", style="ContentInteriorHeader.TLabel").grid(row=0, column=3, sticky="w", padx=pad)
        self._cache_header_widths() #Grab width of headers for the table spacing
        ttk.Separator(self.table_container, orient="horizontal", style="InternalSeparator.TSeparator").grid(row=1, column=0, sticky="ew")
        new_scrollable_frame = ScrollableFrame(self.table_container, self.colors, inner=True, invisible_scrollbar=False)
        new_scrollable_frame.grid(row=2, column=0, sticky="nsew", padx=pad)
        self.scrollable_frame = new_scrollable_frame.inner_frame
    
    def _cache_header_widths(self):
        self.header_frame.update_idletasks()
        self.header_widths = []
        for col in range(4):
            bbox = self.header_frame.grid_bbox(column=col, row=0)
            self.header_widths.append(bbox[2])  #width in pixels
        self.header_widths[3] = round(self.header_widths[3]*0.9)
    
    def _browse_folder(self):
        self.import_button.config(state="disabled")
        folder = filedialog.askdirectory()
        if folder:
            self.current_folder = folder
            self.folder_entry.delete(0, tk.END)
            self.folder_entry.insert(0, folder)
            self._populate_treeview()
        
    def _folder_up(self):
        parent_folder = os.path.dirname(self.current_folder)
        if parent_folder == self.current_folder: return
        self.current_folder = parent_folder
        self.folder_entry.delete(0, tk.END)
        self.folder_entry.insert(0, parent_folder)
        self._populate_treeview()
    
    def _populate_treeview(self):
        self.tree.delete(*self.tree.get_children())
        try:
            with os.scandir(self.current_folder) as entries:
                folders = []
                files = []
                for entry in entries:
                    if entry.is_dir():
                        folders.append(entry.name)
                    elif entry.is_file():
                        files.append(entry.name)
        except Exception:
            return
        folders.sort()
        files.sort(reverse=True)
        for folder in folders:
            self.tree.insert("", "end", text=folder,values=("Folder",))
        for file in files:
            self.tree.insert("", "end", text=file,values=("File",))
    
    def _on_tree_select(self, event, skip:bool=True):
        selected = self.tree.focus()
        if not selected: return #If no item is selected, exit
        item = self.tree.item(selected)
        name = item["text"]
        item_type = item["values"][0]  #Folder or File
        if item_type != "Folder": return  #Do nothing for files
        if os.path.exists(path = os.path.join(self.current_folder, name)):
            path = os.path.join(self.current_folder, name)
        else:
            parent = os.path.dirname(self.current_folder)
            path = os.path.join(parent, name)
        if os.path.isdir(path):
            self.current_folder = path
            self.folder_entry.delete(0, tk.END)
            self.folder_entry.insert(0, path)
            if not skip and os.path.exists(path):
                self._populate_treeview()
    
    def _handle_single_click(self, event):
        if self._single_click_after:
            self.tree.after_cancel(self._single_click_after)
        self._single_click_after = self.tree.after(200, lambda: self._on_tree_select(event, True))
    def _handle_double_click(self, event):
        if self._single_click_after:
            self.tree.after_cancel(self._single_click_after)
            self._single_click_after = None
        self._on_tree_select(event, False)
        
    
    def _start_search_thread(self):
        if self.search_thread and self.search_thread.is_alive():
            return
        self.search_button.config(state="disabled")
        self.import_button.config(state="disabled")
        self.progressbar.set_status("Loading DICOMs")
        self.search_thread = threading.Thread(target=self._search_folder_worker,daemon=True)
        self.search_thread.start()
        self.main_frame.after(100, self._check_search_thread)
    
    def _search_folder_worker(self):
        try:
            files = os.listdir(self.current_folder)
        except Exception:
            self.result_queue.put([])
            return
        dicom_headers = []
        dicom_files = []
        
        # Filter valid DICOM files first
        for file in files:
            full_path = os.path.join(self.current_folder, file)
            if os.path.isfile(full_path):
                dicom_files.append(full_path)
        total_files = len(dicom_files)
        
        # Tell progressbar total steps
        self.main_frame.after(0,lambda: self.progressbar.update(steps=total_files, step=0))
        for index, full_path in enumerate(dicom_files, start=1):
            try:
                ds = pydicom.dcmread(full_path, stop_before_pixels=True)
                dicom_headers.append({
                    "path": full_path,
                    "patient_id": str(getattr(ds, "PatientID", None)),
                    "series_uid": str(getattr(ds, "SeriesInstanceUID", None)),
                    "study_uid": str(getattr(ds, "StudyInstanceUID", None)),
                    "modality": str(getattr(ds, "Modality", "UNKNOWN")),
                    "machine_name": str(getattr(ds, "StationName", "")),
                    "series_description": str(getattr(ds, "SeriesDescription", "No Description")),
                    "instance_number": getattr(ds, "InstanceNumber", 0)})
            except Exception:
                pass
            # Update progress in main thread
            self.main_frame.after(0,lambda step=index: self.progressbar.update(steps=total_files,step=step))
        grouped = self._group_by_series(dicom_headers)
        self.result_queue.put(grouped)
    
    def _check_search_thread(self):
        if self.search_thread.is_alive():
            self.main_frame.after(100, self._check_search_thread)
        else:
            results = self.result_queue.get()
            self._populate_table(results)
            self.search_button.config(state="normal")
            self.progressbar.set_status("")
            self.progressbar.clear()
    
    def _group_by_series(self, dicom_headers):
        series_dict = {}
        for item in dicom_headers:
            series_uid = item["series_uid"]
            if not series_uid:
                continue
            if series_uid not in series_dict:
                series_dict[series_uid] = {
                    "filepaths": item["path"],
                    "series_uid": series_uid,
                    "study_uid": item["study_uid"],
                    "patient_id": item["patient_id"],
                    "modality": item["modality"],
                    "machine_name": item["machine_name"],
                    "series_description": item["series_description"],
                    "files": [],
                    "instance_count": 0}
            series_dict[series_uid]["files"].append(item["path"])
            series_dict[series_uid]["instance_count"] += 1
        # Sort CT slices by InstanceNumber (important clinically)
        for series in series_dict.values():
            if series["modality"] == "CT":
                series["files"].sort()
        return list(series_dict.values())
    
    def _populate_table(self, series_list):
        pad = self.scale(5)
        for widget in self.scrollable_frame.winfo_children():
            widget.destroy()
        self.table_rows.clear()
        self.scrollable_frame.grid_columnconfigure(0, weight=1)
        self.patientID = ""
        self.patientID_multiple_warning = False
        for row_index, series in enumerate(series_list):
            temp_patientID = series.get("patient_id", "")
            if self.patientID:
                if temp_patientID != self.patientID: #Check if multiple IDs are detected
                    self.patientID_multiple_warning = True
            else:
                self.patientID = temp_patientID
            row_frame = tk.Frame(self.scrollable_frame, relief="ridge", bd=1)
            row_frame.grid(row=row_index, column=0, sticky="ew", pady=1)
            for col_index, width in enumerate(self.header_widths):
                row_frame.grid_columnconfigure(col_index, minsize=width)
            selected_var = tk.BooleanVar(value=True)
            #Checkbox
            chk = tk.Checkbutton(row_frame, variable=selected_var)
            chk.grid(row=0, column=0, padx=pad, sticky="ne")
            #Series Description
            desc_label = tk.Label(row_frame,text=series.get("series_description", "No Description"),anchor="w", justify="left", wraplength=self.header_widths[1]-pad*2)
            desc_label.grid(row=0, column=1, padx=pad, sticky="new")
            #Modality
            modality = series.get("modality", "UNKNOWN")
            if modality == "CT" and series.get("machine_name","") in self.settings.cbct_image_convertion_lookup.keys(): #If image is from probeam, assume cbct
                modality = series["modality"] = "CBCT"
            modality_label = tk.Label(row_frame,text=modality,anchor="w")
            modality_label.grid(row=0, column=2, padx=pad, sticky="new")
            #Operation
            operations = ["None", "Rename", "Change UID"]
            operation_cb = ttk.Combobox(row_frame,values=operations,state="readonly")
            operation_cb.grid(row=0, column=3, padx=pad, sticky="new")
            #Default logic
            if modality in ("CT", "MR", "CBCT"):
                operation_cb.set("Rename")
            elif modality == "RTSTRUCT":
                operation_cb.set("Change UID")
            else:
                operation_cb.set("None")
            # Store state
            self.table_rows.append({"selected": selected_var,"operation": operation_cb,"series": series})
        if self.table_rows: #Enable import button if rows exist
            self.import_button.config(state="normal")
        else:
            self.import_button.config(state="disabled")
        if self.patientID_multiple_warning:
            messagebox.showwarning("Multiple IDs", "During import, more than one patient ID was detected!\nThis could be due to anonymization or mixups.\nMake sure to double check before continuing.")
        
    def _start_import(self):
        global rs_patient
        if self.import_mode.get() == "current" and rs_case == "":
            messagebox.showerror("No open patient", "Import to current patient is selected, \nbut no patient is open!\nPlease open a patient or select [Import as new patient]!")
            return
        #Check if patient exists in database
        if self.patientID:
            existing_patients = self.patient_db.QueryPatientInfo(Filter = {'PatientID': self.patientID})
            print("existing_patients", existing_patients)
            if existing_patients and self.import_mode.get() == "new":
                print("existing_patients[:3]",existing_patients[:3])
                existing_patients_string = "\n - " + "\n - ".join(p.get("PatientID", None) for p in existing_patients[:3])
                if len(existing_patients) > 3: existing_patients_string += "\n   ..."
                first_patient_id = existing_patients[0].get('PatientID',None)
                answer = messagebox.askyesno("Existing patient detected!", f"The patient ID already exists in the database!\n\nDatabase found:{existing_patients_string}\n\nYES: Open and import to the top patient ({first_patient_id})\nNO: Import as new anyways")
                if answer: 
                    self._prompt_open_patient(open_patient=True)
                    if not rs_case: 
                        messagebox.showerror("Import stopped!", "The patient could not be opened for imports.\nTry manually if the fault is not detected.")
                        return
                    self.import_mode.get() == "current"
        
        self.progressbar.set_status("Pre processing")
        self.progressbar.update(steps=4, step=1)
        self.patient_db = cc.get_current("PatientDB")
        series_to_import  = []
        rename_dict = {}
        self.number_of_files = 0
        for row in self.table_rows:
            if not row["selected"].get():
                continue
            series = row["series"]
            operation = row["operation"].get()
            self.number_of_files += series["instance_count"]
            #Pre processing
            if operation == "Change UID" and series["modality"] == "RTSTRUCT":
                self._change_uid(series["filepaths"])
            #Import
            series_to_import.append({
                'PatientID': series["patient_id"],
                'StudyInstanceUID': series["study_uid"],
                'SeriesInstanceUID': series["series_uid"]})
            #Renaming
            if operation == "Rename" and series["modality"] in ("CT", "MR", "PET", "CBCT"):
                description = series.get("series_description", "No Description")
                machine_name = series.get("machine_name", "UNKNOWN")
                regex_pattern = self.settings.detection_4dct_description_lookup_regex.get(machine_name)
                try:
                    if regex_pattern and _regex_parser(regex_pattern, description):
                        number = _regex_parser(self.settings.naming_4dct_description_lookup_regex.get(machine_name), description)
                        rename_dict[series["series_uid"]] = f"{number}%"
                    else:
                        rename_dict[series["series_uid"]] = series["modality"]
                except Exception as e:
                    print("Unable to parse regex during import.")
                    print("Error", e)
        if not series_to_import : return
        estimated_import_time = 0.3*self.number_of_files #Approximate
        self.progressbar.set_status(f"Importing ({10*int(estimated_import_time*0.075)}-{10*int(estimated_import_time*0.125)} sec)")
        self.progressbar.update(steps=4, step=2)
        if self.import_mode.get() == "new":
            warnings = self.patient_db.ImportPatientFromPath(Path=self.current_folder, SeriesOrInstances=series_to_import)
        else:
            if not rs_patient: rs_patient = cc.get_current("Patient")
            warnings = rs_patient.ImportDataFromPath(Path=self.current_folder, SeriesOrInstances=series_to_import, CaseName=rs_case.CaseName)
        if warnings:
            print("Import warnings:", warnings)
        if rename_dict:
            self.progressbar.set_status("Post processing")
            self.progressbar.update(steps=4, step=3)
            self._change_name_of_examination(rename_dict)
        
        self.progressbar.update(steps=4, step=4)
        self.progressbar.set_status("")
        self.progressbar.clear()
        messagebox.showinfo("Import successfull!", "The import finished!")
        self.importer(self.main_frame, self.extra_frame, self.settings, self.colors)
    
    def _change_uid(self, filepath: str):
        try:
            ds = pydicom.dcmread(filepath, force=True)
            #old_series_uid = ds.SeriesInstanceUID
            old_sop_uid = ds.SOPInstanceUID
            #new_series_uid = generate_uid()
            new_sop_uid = generate_uid()
            #ds.SeriesInstanceUID = new_series_uid
            ds.SOPInstanceUID = new_sop_uid
            # Keep file meta in sync
            if "MediaStorageSOPInstanceUID" in ds.file_meta:
                ds.file_meta.MediaStorageSOPInstanceUID = new_sop_uid
            ds.save_as(filepath, write_like_original=False)
            print(f"Changed UID for: {filepath}")
            print(f" - Old: {old_sop_uid}\n - New: {new_sop_uid}")
        except Exception as e:
            print(f"Failed to change UID for {filepath}: {e}")
    
    def _change_name_of_examination(self, imported_exams: dict[str, str]):
        """This function changes the name of an imported exam, provided that such instructions are present 
        in [imported_exams]. The dict contains keys that are the series_uid of each exam, with the value 
        containing the suffix placed after the date, such that the name becomes [yyyy.mm.dd SUFFIX]."""
        global rs_case, rs_patient, rs_examination
        if not rs_case:
            try:
                rs_case = cc.get_current("Case")
                rs_patient = cc.get_current("Patient")
                rs_examination = cc.get_current("Examination")
            except:
                self._prompt_open_patient()
                if not rs_case:
                    return
        if not imported_exams: return
        for exam in rs_case.Examinations:
            exam_uid = exam.Series[0].ImportedDicomUID
            if exam_uid in imported_exams.keys():
                datetime = exam.GetExaminationDateTime()
                if datetime:
                    temp_examName = f"{datetime.Year:04d}.{datetime.Month:02d}.{datetime.Day:02d}"+" "+imported_exams[exam_uid]
                    updated_exams_list = [e.Name for e in rs_case.Examinations]
                    final_examName = _unique_name(base=temp_examName, existing=updated_exams_list) #attempt to find a unique name
                    exam.Name = final_examName
                    
                #Override modality if machine is in convertion list
                try:
                    DICOMdata = exam.GetAcquisitionDataFromDicom()
                    station_name = DICOMdata['EquipmentModule']['StationName']
                    if station_name:
                        modality_override = self.settings.cbct_image_convertion_lookup.get(station_name, None)
                        print("Attempting machine override to: ",modality_override)
                        if modality_override is not None:
                            exam.EquipmentInfo.SetImagingSystemReference(ImagingSystemName=modality_override)
                except Exception as e:
                    print("An error occured during image system change: ", e)
    
    #This function is used to open patients
    def _prompt_open_patient(self, open_patient=False):
        global rs_case, rs_patient, rs_examination
        if not open_patient: #If required to ask before opening
            open_patient = messagebox.askyesno("Open patient?", "The dicom files have been imported succesfully.\n\nIf any post processing has been scheduled, the patient must be opened now!\n\nDo you want to open the imported patient?")
        if open_patient:
            patients = self.patient_db.QueryPatientInfo(Filter = {'PatientID': self.patientID})
            if not patients: messagebox.showerror("Query Error", "Unable to locate import.\nCheck manually!\n\nContant johsob for support.")
            while True:
                try:
                    rs_patient = self.patient_db.LoadPatient(PatientInfo = patients[-1])
                    if len(rs_patient.Cases) > 0:
                        caseNR = len(rs_patient.Cases) -1
                        rs_patient.Cases[caseNR].SetCurrent()
                        rs_case = cc.get_current("Case")
                    plans = self.patient_db.QueryPlanInfo(PatientInfo=patients[-1], Filter={}, UseIndexService=False)
                    if plans:
                        approved = [p for p in plans if p.get("IsApproved")]
                        def sort_by_last_modified(p):
                            return p.get("LastModified", "")
                        if approved:
                            selected_plan = max(approved, key=sort_by_last_modified)
                        else:
                            selected_plan = max(plans, key=sort_by_last_modified)
                        rs_case.TreatmentPlans[selected_plan.get("Name")].SetCurrent()
                        rs_examination = cc.get_current("Examination")
                    
                    break
                except Exception as e:
                    print(e)
                    answer = messagebox.askyesno("Query Error - Try again?", f"Unable to open patient!\nThe following error occured:\n\n---------------\n{e}\n---------------\n\nIf the error is not due lincense availability, contact johsob.\n\nWould you like to try opening again?")
                    if not answer: 
                        self.progressbar.set_status("")
                        self.progressbar.clear()
                        break

class QuickImageEdit:
    def __init__(self, progressbar: StepProgressBar):
        self.progressbar = progressbar
        self.columns = ["Name", "Description", "Modality", "Date", "System", "Fraction"]
        self.editable_columns = {"Name", "System", "Fraction"}

    def build_ui(self, settings, colors, main_frame, extra_frame):
        self.settings = settings
        self.scale = settings.scale
        self.colors = colors
        
        self.main_frame = main_frame
        self.main_frame.grid_propagate(False)
        self.main_frame.rowconfigure(1, weight=1)
        self.main_frame.columnconfigure(0, weight=1)
        self.extra_frame = extra_frame
        self.extra_frame.grid_propagate(False)
        

        self.exams = rs_case.Examinations
        self.exams = sorted(self.exams, key=lambda exam: exam.Name or "")
        self.initial_state = []
        self.entries = []
        self.column_widths = {}
        self.batch_tool_row = 0

        #Clear old content
        for widget in list(self.main_frame.winfo_children()) + list(self.extra_frame.winfo_children()):
            widget.destroy()

        #Build panels
        self._build_left_panel()
        self._build_right_panel()

    # ------------------------------------------------------------------
    # LEFT PANEL (table)
    # ------------------------------------------------------------------
    def _build_left_panel(self):
        pad5 = self.scale(5)

        #Title
        title_frame = tk.Frame(self.main_frame, bg=self.colors.content_background)
        title_frame.grid(row=0, column=0, sticky="ew", padx=pad5, pady=(pad5, 0))
        title_frame.columnconfigure(0, weight=1)

        ttk.Label(
            title_frame,
            text="Quick Image Edit",
            style="Header1.TLabel"
        ).grid(row=0, column=0, sticky="w")

        ttk.Button(title_frame, text="Reset", style="Stop.TButton", command=self._on_clear_changes).grid(row=0, column=1, sticky="e", padx=(pad5, 0))
        ttk.Button(title_frame, text="Save All", style="Start.TButton", command=self._on_save_all).grid(row=0, column=2, sticky="e", padx=(pad5, 0))

        #Table container
        table_frame = tk.Frame(self.main_frame, bg=self.colors.content_background)
        table_frame.grid(row=1, column=0, sticky="nsew", padx=pad5, pady=pad5)
        table_frame.columnconfigure(0, weight=1)
        table_frame.rowconfigure(1, weight=1)

        #Header
        header_frame = ttk.Frame(table_frame, style="ContentInterior.TFrame")
        header_frame.grid(row=0, column=0, sticky="nsew")
        
        #Scrollable rows
        self.scrollable = ScrollableFrame(table_frame, self.colors, inner=True, invisible_scrollbar=False)
        self.scrollable.grid(row=1, column=0, sticky="nsew")

        #Compute column widths
        self._compute_column_widths()
        
        # Header column sizes
        for col_index, col_name in enumerate(self.columns):
            header_frame.columnconfigure(
                col_index,
                weight=1,
                minsize=int(self.column_widths[col_name])
            )
        
        # Data column sizes
        for col_index, col_name in enumerate(self.columns):
            self.scrollable.inner_frame.columnconfigure(
                col_index,
                weight=1,
                minsize=int(self.column_widths[col_name])
            )
        
        #Create labels
        for col_index, col_name in enumerate(self.columns):
            lbl = ttk.Label(header_frame,text=col_name,style="ContentInteriorHeader.TLabel",anchor="w")
            lbl.grid(row=0, column=col_index, sticky="ew", padx=(0, pad5))

        #Populate rows
        self._populate_rows()

    def _compute_column_widths(self):
        self.main_frame.update_idletasks()
        total_width = self.main_frame.winfo_width() or 800

        pad_total = self.scale(20)
        available_width = max(total_width - pad_total, 400)

        weights = {
            "Name": 1.5,
            "Description": 3.0,
            "Modality": 0.8,
            "Date": 1.0,
            "System": 1.0,
            "Fraction": 0.7,
        }
        total_weight = sum(weights.values())

        for col in self.columns:
            self.column_widths[col] = available_width * (weights[col] / total_weight)

    def _populate_rows(self):
        pad2 = self.scale(2)
        pad5 = self.scale(5)

        for row_index, exam in enumerate(self.exams):
            self.progressbar.set_status("Reading images...")
            self.progressbar.update(len(self.exams), row_index)

            data = exam.GetAcquisitionDataFromDicom()
            series = data.get("SeriesModule", {})

            row_state = {
                "Name": exam.Name,
                "Description": series.get("SeriesDescription", ""),
                "Modality": exam.EquipmentInfo.Modality,
                "Date": series.get("SeriesDateTime", ""),
                "System": getattr(getattr(exam.EquipmentInfo, "ImagingSystemReference", None),"ImagingSystemName",""),
                "Fraction": exam.ImportFraction,
            }
            self.initial_state.append(row_state)

            row_entries = {}

            for col_index, col_name in enumerate(self.columns):
                value = row_state[col_name]

                e = ttk.Entry(self.scrollable.inner_frame, style="Entry1.TEntry")
                e.grid(row=row_index, column=col_index, sticky="ew", padx=(0, pad5), pady=(pad2, pad2))

                #char_width = max(int(self.column_widths[col_name] / self.scale(7)), 5)
                #e.configure(width=char_width)

                e.insert(0, str(value))
                e.configure(
                    background=self.colors.contentsub_background,
                    foreground=self.colors.contentsub_foreground
                )

                if col_name not in self.editable_columns:
                    e.configure(state="disabled")
                else:
                    e.bind("<KeyRelease>", lambda event, r=row_index, c=col_name: self._on_entry_changed(r, c))

                row_entries[col_name] = e

            self.entries.append(row_entries)
        self.progressbar.clear()

    # ------------------------------------------------------------------
    # RIGHT PANEL (batch tools + console)
    # ------------------------------------------------------------------
    def _build_right_panel(self):
        pad5 = self.scale(5)

        self.extra_frame.rowconfigure(1, weight=2)
        self.extra_frame.rowconfigure(2, weight=1)
        self.extra_frame.columnconfigure(0, weight=1)
        

        # Title
        title_frame = tk.Frame(self.extra_frame, bg=self.colors.content_background)
        title_frame.grid(row=0, column=0, sticky="ew", padx=pad5, pady=(pad5, 0))
        ttk.Label(title_frame, text="Batch operations", style="Header1.TLabel").grid(row=0, column=0, sticky="w")

        # Batch tools
        tools_container = tk.Frame(self.extra_frame, bg=self.colors.content_background)
        tools_container.grid(row=1, column=0, sticky="nsew", padx=pad5, pady=pad5)
        tools_container.columnconfigure(0, weight=1)
        tools_container.rowconfigure(0, weight=1)

        self.tools_scroll = ScrollableFrame(tools_container, self.colors, inner=True, invisible_scrollbar=False)
        self.tools_scroll.grid(row=0, column=0, sticky="nsew")
        self.tools_scroll.inner_frame.columnconfigure(0, weight=1)
        self.tools_scroll.inner_frame.rowconfigure(0, weight=1)

        self._add_batch_tool("Input validation", self._on_validate_all)
        self._add_batch_tool("Autodetect fraction", self._on_autodetect_fraction)
        self._add_batch_tool("Suggest naming", self._on_suggest_naming)
        self._add_batch_tool("Apply to all", self._on_apply_to_all)
        self._add_batch_tool("Clear changes", self._on_clear_changes)

        # Console
        console_frame = tk.Frame(self.extra_frame, bg=self.colors.content_background)
        console_frame.grid(row=2, column=0, sticky="nsew", padx=pad5, pady=(0, pad5))
        console_frame.rowconfigure(0, weight=1)

        self.console = tk.Text(console_frame, height=5, wrap="word", bg=self.colors.window_background, 
                               fg=self.colors.window_foreground, relief="sunken", bd=1)
        self.console.grid(row=0, column=0, sticky="nsew")

        scrollbar = ttk.Scrollbar(console_frame, orient="vertical", command=self.console.yview)
        scrollbar.grid(row=0, column=1, sticky="ns")
        self.console.configure(yscrollcommand=scrollbar.set)

    def _add_batch_tool(self, text, command):
        btn = ttk.Button(
            self.tools_scroll.inner_frame,
            text=text,
            style="ButtonContent.TButton",
            command=command
        )
        btn.grid(row=self.batch_tool_row, column=0, sticky="ew", padx=self.scale(5), pady=(0, self.scale(5)))
        self.batch_tool_row += 1

    # ------------------------------------------------------------------
    # ENTRY CHANGE COLORING
    # ------------------------------------------------------------------
    def _on_entry_changed(self, row_index, col_name):
        entry = self.entries[row_index][col_name]
        current = entry.get()
        initial = str(self.initial_state[row_index][col_name])

        if current == initial:
            entry.configure(
                background=self.colors.contentsub_background,
                foreground=self.colors.contentsub_foreground
            )
        else:
            entry.configure(
                background=self.colors.warning_background,
                foreground=self.colors.warning_foreground
            )

    # ------------------------------------------------------------------
    # STUBS FOR LATER
    # ------------------------------------------------------------------
    def _on_validate_all(self):
        self._log("Validation not implemented yet.")

    def _on_autodetect_fraction(self):
        self._log("Autodetect fraction not implemented yet.")

    def _on_suggest_naming(self):
        self._log("Suggest naming not implemented yet.")

    def _on_apply_to_all(self):
        self._log("Apply to all not implemented yet.")

    def _on_clear_changes(self):
        for r, row in enumerate(self.entries):
            for col, entry in row.items():
                if col not in self.editable_columns:
                    continue
                entry.delete(0, tk.END)
                entry.insert(0, str(self.initial_state[r][col]))
                entry.configure(
                    background=self.colors.contentsub_background,
                    foreground=self.colors.contentsub_foreground
                )
        self._log("Changes cleared.")

    def _on_save_all(self):
        self._log("Save All pressed (logic not implemented yet).")

    def _log(self, msg):
        self.console.insert("end", msg + "\n")
        self.console.see("end")



class quick_4d_preparation:
    def __init__(self, progressbar: StepProgressBar):
        self.progressbar = progressbar
    def prepare_4D(self, main_frame, extra_frame, settings, colors):
        """This function opens the 4D"""
        self.main_frame = main_frame
        self.extra_frame = extra_frame
        self.extra_frame.grid_propagate(False)
        self.extra_frame.grid_rowconfigure(0, weight=0)
        self.extra_frame.grid_rowconfigure(1, weight=1)
        self.extra_frame.grid_columnconfigure(0, weight=1)
        self.settings = settings
        self.colors = colors
        self.scale = settings.scale
        #Clear
        for widget in list(self.main_frame.winfo_children())+list(extra_frame.winfo_children()):
            widget.destroy()
        
        
    
def _shift_roi_to_direction(roi_geometry, examination, isocenter, direction, margin=-1, direction_iso=None):
    """Shifts an ROI to a specific direction relative to the isocenter. Used by Planning/Template/Structures function"""
    #Get bounding box and ROI center
    bbox = roi_geometry.GetBoundingBox()
    min_c = bbox[0]
    max_c = bbox[1]
    roi_center_x = (min_c.x + max_c.x) / 2
    roi_center_y = (min_c.y + max_c.y) / 2
    roi_center_z = (min_c.z + max_c.z) / 2
    half_width  = (max_c.x - min_c.x) / 2
    half_depth  = (max_c.y - min_c.y) / 2
    half_height = (max_c.z - min_c.z) / 2
    #Determine target ROI center
    direction = direction.lower().strip()
    direction_map = {
        'left':  ('x', +1),
        'right': ('x', -1),
        'front': ('y', -1),
        'back':  ('y', +1),
        'down':  ('z', -1),
        'up':    ('z', +1)}
    axis, sign = direction_map[direction]
    half_extents = {'x': half_width, 'y': half_depth, 'z': half_height}
    # Target center on the active axis
    target = {'x': isocenter['x'],'y': isocenter['y'],'z': isocenter['z']}
    if direction_iso is not None:
        target[axis] = direction_iso[axis] + sign * (half_extents[axis] + margin)
    else:
        target[axis] = isocenter[axis] + sign * (half_extents[axis] + margin)
    #Compute required shift (from current ROI center to target center)
    shift_x = target['x'] - roi_center_x
    shift_y = target['y'] - roi_center_y
    shift_z = target['z'] - roi_center_z
    #Transformation matrix
    transformation_matrix = {
        'M11': 1, 'M12': 0, 'M13': 0, 'M14': shift_x,
        'M21': 0, 'M22': 1, 'M23': 0, 'M24': shift_y,
        'M31': 0, 'M32': 0, 'M33': 1, 'M34': shift_z,
        'M41': 0, 'M42': 0, 'M43': 0, 'M44': 1}
    #Apply
    roi_geometry.OfRoi.TransformROI3D(Examination=examination,TransformationMatrix=transformation_matrix)

def _get_center_of_roi(beamset, roi_name: str) -> dict:
    """Helperfunction to get actual center of roi, based on bounding box"""
    BODY_boundingbox_min, BODY_boundingbox_max = beamset.DependentSubStructureSet.RoiStructures[roi_name].GetBoundingBox()
    cx, cy, cz = ((BODY_boundingbox_max[k] + BODY_boundingbox_min[k]) / 2 for k in ("x", "y", "z"))
    return {'x': cx, 'y': cy, 'z': cz}

def _unique_name(base: str, existing: list[str], max_tries: int = 50) -> str:
    """This function finds a unique name based on the base name"""
    if base not in existing:
        return base
    for i in range(2, max_tries + 1):
        candidate = f"{base}_{i}"
        if candidate not in existing:
            return candidate
    raise ValueError(f"No unique name available for '{base}' up to {max_tries}.")

def _regex_parser(pattern: str, text: str) -> str:
    """This reusable function takes a regex pattern and applies it to the text."""
    return re.search(pattern, text)

def _check_roi_overlap(structureset, roi_a: str, roi_b: str):
    """Return True if RoiA and RoiB overlap (DSC > 0), else False."""
    result = structureset.ComparisonOfRoiGeometries(RoiA=roi_a, RoiB=roi_b, ComputeDistanceToAgreementMeasures=False)
    dsc = result.get("DiceSimilarityCoefficient", 0.0)
    return dsc > 0

def _get_ct_bounding_box(exam, margin_cm: float = 0):
    """
    Returns CT bounding box as (min_corner, max_corner).
    margin_cm : float : Optional inward margin applied on all sides.
    """

    p_min, p_max = exam.Series[0].ImageStack.GetBoundingBox()
    ct_min = {
        "x": p_min.x + margin_cm,
        "y": p_min.y + margin_cm,
        "z": p_min.z + margin_cm,
    }
    ct_max = {
        "x": p_max.x - margin_cm,
        "y": p_max.y - margin_cm,
        "z": p_max.z - margin_cm,
    }
    return ct_min, ct_max

def _get_roi_bounding_box(beamset, roi_name, margin=0):
    bbox_min, bbox_max = (beamset.DependentSubStructureSet.RoiStructures[roi_name].GetBoundingBox())

    if margin:
        bbox_min = {k: bbox_min[k] - margin for k in ("x", "y", "z")}
        bbox_max = {k: bbox_max[k] + margin for k in ("x", "y", "z")}

    return bbox_min, bbox_max


def _create_z_box(beamset, exam, box_roi_name, target_roi, sup_inf_margin_cm=5):
    """
    Create a box ROI spanning:
    - BODY in left/right/anterior/posterior
    - TARGET in superior/inferior + margin
    """

    body_min, body_max = _get_roi_bounding_box(beamset, "BODY")
    target_min, target_max = _get_roi_bounding_box(beamset, target_roi)

    x_size = body_max["x"] - body_min["x"]
    y_size = body_max["y"] - body_min["y"]
    z_size = (target_max["z"] - target_min["z"]) + 2 * sup_inf_margin_cm

    center = {
        "x": (body_min["x"] + body_max["x"]) / 2,
        "y": (body_min["y"] + body_max["y"]) / 2,
        "z": (target_min["z"] + target_max["z"]) / 2}

    roi = rs_case.PatientModel.RegionsOfInterest[box_roi_name]

    roi.CreateBoxGeometry(
        Size={"x": x_size,"y": y_size,"z": z_size},
        Examination=exam,
        Center=center,
        Representation="TriangleMesh",
        VoxelSize=None)

def _adjust_dose_grid_to_target_extent(
        beamset,
        exam,
        target_roi: str,
        margin_cm: float = 5.0,
        temp_box_roi: str = "zzSCRIPT_TargetBox",
        temp_intersection_roi: str = "zzSCRIPT_BODY_TargetExtent",
        delete_temp_rois: bool = True):
    """
    Adjust the dose grid extent to cover BODY only in the superior/inferior
    range of the target ROI (+ margin).

    Parameters
    ----------
    beamset : RayStation BeamSet
    exam : RayStation Examination
    target_roi : str
        Name of target structure.
    margin_cm : float
        Superior/inferior margin around target.
    delete_temp_rois : bool
        Delete temporary helper ROIs after use.
    """

    rs_case = cc.get_current("Case")

    def create_roi_if_missing(name, color="Yellow"):
        if name not in [r.Name for r in rs_case.PatientModel.RegionsOfInterest]:
            rs_case.PatientModel.CreateRoi(Name=name, Color=color, Type="Control")

    # BODY and target bounding boxes
    body_min, body_max = _get_roi_bounding_box(beamset, "BODY", margin=1)
    target_min, target_max = _get_roi_bounding_box(beamset, target_roi)

    # Create box geometry
    create_roi_if_missing(temp_box_roi)

    x_size = body_max["x"] - body_min["x"]
    y_size = body_max["y"] - body_min["y"]
    z_size = (target_max["z"] - target_min["z"] + 2 * margin_cm)

    center = {
        "x": (body_min["x"] + body_max["x"]) / 2,
        "y": (body_min["y"] + body_max["y"]) / 2,
        "z": (target_min["z"] + target_max["z"]) / 2}

    rs_case.PatientModel.RegionsOfInterest[temp_box_roi].CreateBoxGeometry(
        Size={"x": x_size, "y": y_size, "z": z_size},
        Examination=exam,
        Center=center,
        Representation="TriangleMesh",
        VoxelSize=None)

    # Create BODY intersection with box

    create_roi_if_missing(temp_intersection_roi)
    rs_case.PatientModel.RegionsOfInterest[temp_intersection_roi].CreateAlgebraGeometry(
        Examination=exam,
        Algorithm="Auto",

        ExpressionA={
            "Operation": "Union",
            "SourceRoiNames": ["BODY"],
            "MarginSettings": {
                "Type": "Expand",
                "Superior": 0,
                "Inferior": 0,
                "Anterior": 0,
                "Posterior": 0,
                "Right": 0,
                "Left": 0
            }
        },

        ExpressionB={
            "Operation": "Union",
            "SourceRoiNames": [temp_box_roi],
            "MarginSettings": {
                "Type": "Expand",
                "Superior": 0,
                "Inferior": 0,
                "Anterior": 0,
                "Posterior": 0,
                "Right": 0,
                "Left": 0
            }
        },

        ResultOperation="Intersection",
        ResultMarginSettings={
            "Type": "Expand",
            "Superior": 0,
            "Inferior": 0,
            "Anterior": 0,
            "Posterior": 0,
            "Right": 0,
            "Left": 0
        }
    )

    # Intersection bounding box
    dose_min, dose_max = _get_roi_bounding_box(beamset, temp_intersection_roi, margin=1)

    # CT bounding box
    ct_min, ct_max = _get_ct_bounding_box(exam=exam, margin_cm=-0.5)

    # Constrain to CT extent
    dose_min = {
        "x": max(dose_min["x"], ct_min["x"]),
        "y": max(dose_min["y"], ct_min["y"]),
        "z": max(dose_min["z"], ct_min["z"])}
    dose_max = {
        "x": min(dose_max["x"], ct_max["x"]),
        "y": min(dose_max["y"], ct_max["y"]),
        "z": min(dose_max["z"], ct_max["z"])}

    # Keep existing dose voxel size
    dose_grid = beamset.FractionDose.InDoseGrid
    voxel_size = {
        "x": dose_grid.VoxelSize.x,
        "y": dose_grid.VoxelSize.y,
        "z": dose_grid.VoxelSize.z}

    # Calculate voxel counts
    nx = max(1, int(floor((dose_max["x"] - dose_min["x"]) / voxel_size["x"])))
    ny = max(1, int(floor((dose_max["y"] - dose_min["y"]) / voxel_size["y"])))
    nz = max(1, int(floor((dose_max["z"] - dose_min["z"]) / voxel_size["z"])))

    # Apply dose grid
    beamset.UpdateDoseGrid(
        Corner=dose_min,
        VoxelSize=voxel_size,
        NumberOfVoxels={"x": nx, "y": ny, "z": nz})

    print(
        f"Updated dose grid:\n"
        f"Corner = {dose_min}\n"
        f"Voxel size = {voxel_size}\n"
        f"Voxels = ({nx}, {ny}, {nz})"
    )

    # Cleanup
    if delete_temp_rois:
        for roi_name in (temp_box_roi, temp_intersection_roi):
            try:
                rs_case.PatientModel.RegionsOfInterest[
                    roi_name
                ].DeleteRoi()
            except Exception:
                pass

def _convert_mplfigures_to_images(figures):
    """
    Convert a list of Matplotlib Figure objects into PIL images.
    Each figure is rendered into an in-memory PNG buffer and then loaded as a
    PIL Image. 

    Parameters: figs : iterable of matplotlib.figure.Figure
    Returns: list of PILImages
    Notes: The returned image objects must be kept referenced (e.g. stored 
    in a list) to prevent them from being garbage-collected by Tkinter.
    """
    images = []
    for figure in figures:
        buf = BytesIO()
        figure.savefig(buf, format="png", bbox_inches="tight", pad_inches=0)
        buf.seek(0)
        img = Image.open(buf).convert("RGB")
        images.append(img)
    return images

def _reset_frame(frame: tk.Frame):
    """This function resets the grid of the provided frame"""
    cols, rows = frame.grid_size()
    for i in range(rows):
        frame.grid_rowconfigure(i, weight=0)
    for i in range(cols):
        frame.grid_columnconfigure(i, weight=0)

    
##############################################################################################################
def app_pause(root: tk.Tk):
    """A function to pause the script in order to use raystation functions"""
    root.iconify()
    cc.await_user_input("Script is paused...")
    root.deiconify()
    root.lift()
    root.focus_force()

def app(zoom_mode = "normal") -> str:
    """Main app window. Input will determine fullscreen or normal."""
    
    #Setup
    def restart_parameter(mode):
        nonlocal app_mode
        app_mode = mode
        root.destroy()
    
    def exit_fullscreen(event=None):
        root.attributes("-fullscreen", False)
    
    app_mode = None
    root = tk.Tk()
    root.bind("<Escape>", exit_fullscreen)
    colors = Color_scheme()
    settings = Settings(root, zoom_mode)
    scale = settings.scale
    
    #App window
    root.title("TPS-Menu")
    root.geometry(f"{settings.window_width}x{settings.window_height}+{settings.window_corner_left}+{settings.window_corner_top}") #Window size and centering
    root.configure(bg=colors.window_background)
    root.grid_rowconfigure(0, weight=0)
    root.grid_rowconfigure(1, weight=0)
    root.grid_rowconfigure(2, weight=1)
    root.grid_columnconfigure(0, weight=1)
    
    #Style settings
    style = ttk.Style()
    style.theme_use("clam")
    #   Labels
    style.configure("Title1.TLabel", font=("Helvetica", scale(24,True), "bold"), foreground=colors.content_foreground, background=colors.content_background)
    style.configure("Header1.TLabel", font=("Helvetica", scale(18,True), "bold"), foreground=colors.header1_label_foreground, background=colors.content_background)
    style.configure("HeaderInterior.TLabel", font=("Helvetica", scale(16,True), "bold"), foreground=colors.header1_label_foreground, background=colors.contentinterior_background)
    style.configure("Organization.TLabel", font=("Helvetica", scale(12,True), "bold"), foreground=colors.content_foreground, background=colors.content_background)
    style.configure("Content.TLabel", font=("Helvetica", scale(16,True), "bold"), foreground=colors.content_foreground, background=colors.content_background)
    style.configure("ContentSub.TLabel", font=("Helvetica", scale(16,True), "bold"), foreground=colors.contentsub_foreground, background=colors.contentsub_background)
    style.configure("ContentInterior.TLabel", font=("Helvetica", scale(14,True)), foreground=colors.contentsub_foreground, background=colors.contentinterior_background)
    style.configure("ContentInteriorHeader.TLabel", font=("Helvetica", scale(14,True), "bold"), foreground=colors.contentsub_foreground, background=colors.contentinterior_background)
    style.configure("ProgressBar.TLabel", font=("Helvetica", scale(12,True), "bold"), foreground=colors.header1_label_foreground, background=colors.content_background)
    #   Separators
    border_separator_background = colors.separator_background if raystation_version == "2024" else colors.separator_background_2025
    style.configure("Border.TSeparator", background=border_separator_background)
    style.configure("InternalSeparator.TSeparator", background=colors.separator_internal_background)
    style.configure("Table.TSeparator", background=colors.separator_table_background)
    style.configure("TableLight.TSeparator", background=colors.separator_tablelight_background)
    style.configure("Scrollable.TFrame", background=colors.content_background)
    style.configure("ScrollableInner.TFrame", background=colors.contentinterior_background)
    style.configure("ContentSub.TFrame", background=colors.contentsub_background)
    style.configure("ContentInterior.TFrame", background=colors.contentinterior_background)
    style.configure("ProgressBar.TFrame", background=colors.content_background)
    #   Buttons
    style.configure("ButtonNavigationLarge.TButton", anchor="w" , font=("Helvetica", scale(16), "bold"), foreground=colors.button_foreground, background=colors.button_background, padding=scale(5), width=20)
    style.map("ButtonNavigationLarge.TButton", background=[("active", colors.button_background_hover)], foreground=[("active", colors.button_foreground_hover)])
    style.configure("ButtonNavigationSub.TButton", anchor="w", font=("Helvetica", scale(12), "bold"), foreground=colors.button_foreground, background=colors.button_background, padding=scale(5), width=20)
    style.map("ButtonNavigationSub.TButton", background=[("active", colors.button_background_hover)], foreground=[("active", colors.button_foreground_hover)])
    style.configure("ButtonNavigationInternal.TButton", anchor="center", font=("Helvetica", scale(12), "bold"), foreground=colors.button_foreground, background=colors.content_background, padding=scale(5), borderwidth=0)
    style.map("ButtonNavigationInternal.TButton", background=[("active", colors.button_background_hover)], foreground=[("active", colors.button_foreground_hover)])
    style.configure("ButtonContent.TButton", anchor="center", font=("Helvetica", scale(12), "bold"), foreground=colors.button_foreground, background=colors.button_background, padding=scale(5), width=10)
    style.map("ButtonContent.TButton", background=[("active", colors.button_background_hover)], foreground=[("active", colors.button_foreground_hover)])
    
    style.configure("Start.TButton", anchor="center", font=("Helvetica", scale(12), "bold"), foreground=colors.start_foreground, background=colors.start_background, padding=scale(5))
    style.map("Start.TButton", background=[("active", colors.start_background_hover)], foreground=[("active", colors.start_foreground_hover)])
    style.configure("Stop.TButton", anchor="center", font=("Helvetica", scale(12), "bold"), foreground=colors.stop_foreground, background=colors.stop_background, padding=scale(5))
    style.map("Stop.TButton", background=[("active", colors.stop_background_hover)], foreground=[("active", colors.stop_foreground_hover)])
    style.configure("Warning.TButton", anchor="center", font=("Helvetica", scale(12), "bold"), foreground=colors.warning_foreground, background=colors.warning_background, padding=scale(5))
    style.map("Warning.TButton", background=[("active", colors.warning_background_hover)], foreground=[("active", colors.warning_foreground_hover)])
    style.configure("Standard.TButton", anchor="center", font=("Helvetica", scale(12), "bold"), foreground=colors.button_foreground, background=colors.button_background, padding=scale(5), width=20)
    style.map("Standard.TButton", background=[("active", colors.button_background_hover)], foreground=[("active", colors.button_foreground_hover)])
    
    style.configure("ButtonSmall.TButton", font=("Helvetica", scale(12), "bold"), foreground=colors.button_foreground, background=colors.button_background, padding=scale(5), width=6)
    style.map("ButtonSmall.TButton", background=[("active", colors.button_background_hover)], foreground=[("active", colors.button_foreground_hover)])
    style.configure("ContentInteriorHeaderButton.TButton", font=("Helvetica", scale(12,True), "bold"), foreground=colors.header1_label_foreground, background=colors.contentinterior_background)
    style.map("ContentInteriorHeaderButton.TButton", background=[("active", colors.button_background_hover)], foreground=[("active", colors.button_foreground_hover)])
    #   Comboboxes/entries
    style.configure("Combobox1.TCombobox", font=("Helvetica", scale(16,True), "bold"), padding=(scale(5), scale(5)), foreground=colors.combobox_foreground, background=colors.combobox_background)
    style.configure("ComboboxInterior.TCombobox", font=("Helvetica", scale(10,True)), padding=(scale(5), scale(5)), foreground=colors.combobox_foreground, background=colors.combobox_background)
    style.configure("Entry1.TEntry", font=("Helvetica", scale(16,True), "bold"), padding=(scale(5), scale(5)), foreground=colors.combobox_foreground, background=colors.combobox_background, fieldbackground=colors.combobox_background)
    style.map("Entry1.TEntry",fieldbackground=[("disabled", colors.contentsub_background)],foreground=[("disabled", colors.contentsub_foreground)])
    #   Checkbuttons
    style.configure("ContentInterior.TCheckbutton", font=("Helvetica", scale(10,True)), foreground=colors.contentsub_foreground, background=colors.contentinterior_background)
    style.map("ContentInterior.TCheckbutton",foreground=[("disabled", "#777777"),("active", colors.contentsub_foreground)],background=[("active", colors.contentinterior_background)])
    root.option_add("*TCombobox*Listbox.font", settings.combo_font)
    #   Treeview
    style.configure("Dark.Treeview",foreground=colors.content_foreground,background=colors.content_background, fieldbackground=colors.content_background, bordercolor=colors.contentinterior_background, borderwidth=1)
    style.map( "Dark.Treeview", background=[("selected", colors.warning_background_hover)], foreground=[("selected", colors.warning_foreground_hover)] )
    
    ###
    header_frame = tk.Frame(root, bg=colors.window_background)
    header_frame.grid(row=0,column=0, sticky="ew")
    header_frame.grid_columnconfigure(0, weight=0)   # controls fixed
    header_frame.grid_columnconfigure(1, weight=0)   # separator
    header_frame.grid_columnconfigure(2, weight=1)   # title expands
    header_frame.grid_columnconfigure(3, weight=0)   # separator
    header_frame.grid_columnconfigure(4, weight=0)   # logo fixed

    ctrls_frame = tk.Frame(header_frame, bg=colors.content_background, width=scale(300))
    ctrls_frame.grid(row=0, column=0, padx=scale(5), pady=scale(5), sticky="nsew")
    ctrls_pause_button = ttk.Button(ctrls_frame, style="ButtonSmall.TButton", text="Pause", command=lambda: app_pause(root))
    ctrls_pause_button.grid(row=0, column=0, padx=scale(5), pady=scale(5), sticky="w")
    ctrls_shift_button = ttk.Button(ctrls_frame, style="ButtonSmall.TButton", text="<-->", command=lambda: settings.shift_app(root))
    ctrls_shift_button.grid(row=1, column=0, padx=scale(5), pady=scale(5), sticky="w")
    ctrls_zoommax_button = ttk.Button(ctrls_frame, style="ButtonSmall.TButton", text="Max", command=lambda: restart_parameter("max"))
    ctrls_zoommax_button.grid(row=0, column=1, padx=scale(5), pady=scale(5), sticky="w")
    ctrls_zoomreset_button = ttk.Button(ctrls_frame, style="ButtonSmall.TButton", text="Reset", command=lambda: restart_parameter("normal"))
    ctrls_zoomreset_button.grid(row=1, column=1, padx=scale(5), pady=scale(5), sticky="w")
    
    separator1 = ttk.Separator(header_frame, orient="vertical", style="Border.TSeparator")
    separator1.grid(row=0, column=1, sticky="ns")
    
    title_frame = tk.Frame(header_frame, bg=colors.content_background, width=scale(1200))
    title_frame.grid(row=0, column=2, padx=scale(5), pady=scale(5), sticky="nsew")
    title_label = ttk.Label(title_frame, text="\ (•◡•) /          Treatment Planning Tasks Helper          \ (•◡•) /", style="Title1.TLabel")
    title_label.pack(anchor="center", expand=True, pady=(scale(18),0))
    progressbar = StepProgressBar(title_frame, colors, settings)
    progressbar.pack(anchor="center", expand=True)
    
    separator2 = ttk.Separator(header_frame, orient="vertical", style="Border.TSeparator")
    separator2.grid(row=0, column=3, sticky="ns")
    
    logo_frame = tk.Frame(header_frame, bg=colors.content_background, width=scale(500))
    logo_frame.grid(row=0,column=4,padx=scale(5),pady=scale(5), sticky="nsew")
    logo_label = ttk.Label(logo_frame, text=f"Haukeland University Hospital\n\nUse script at own risk!\nScript version: {version_number}", style="Organization.TLabel")
    logo_label.pack(side="left", padx = scale(5), pady = scale(5))
    settings.draw_HUS_logo(logo_frame, colors)
    
    #Classes
    plan = planning(progressbar, root)
    check = Checks(progressbar, colors)
    import_export = DicomImportExportModule(progressbar)
    quick_image_edit = QuickImageEdit(progressbar)
    
    ###
    separator3 = ttk.Separator(root, orient="horizontal", style="Border.TSeparator")
    separator3.grid(row=1, column=0, sticky="ew")
    
    content_frame = tk.Frame(root, bg=colors.window_background)
    content_frame.grid(row=2, column=0, sticky="nsew")
    content_frame.grid_rowconfigure(0, weight=1)
    content_frame.grid_columnconfigure(0, weight=0)   #nav fixed
    content_frame.grid_columnconfigure(1, weight=0)   #separator
    content_frame.grid_columnconfigure(2, weight=1)   #main expands
    content_frame.grid_columnconfigure(3, weight=0)   #separator
    content_frame.grid_columnconfigure(4, weight=0)   #extra fixed
    
    #Navigation
    navigation_pad_x = scale(5)
    navigation_pad_small = (scale(1),scale(1))
    navigation_pad_large = (scale(9),scale(1))
    navigation_frame = tk.Frame(content_frame, bg=colors.content_background, width=scale(300, True))
    navigation_frame.grid(row=0, column=0, sticky="ns", padx=scale(5), pady=scale(5))
    navigation_frame.grid_columnconfigure(0, weight=0)   # nav fixed
    navigation_title_label = ttk.Label(navigation_frame, text="Navigation", style="Header1.TLabel")
    navigation_title_label.grid(row=0, column=0, padx=scale(5), pady=scale(5), sticky="ew")
    
    #
    navigation_planning_automatic_button = ttk.Button(navigation_frame, style="ButtonNavigationSub.TButton", text="Automatic*", command=lambda: print("Wooo"))
    navigation_planning_automatic_button.grid(row=2, column=0, padx=navigation_pad_x, pady=navigation_pad_small, sticky="e")
    navigation_planning_automatic_button.grid_remove()
    navigation_planning_template_button = ttk.Button(navigation_frame, style="ButtonNavigationSub.TButton", text="Templates", command=lambda: plan.template_based(main_frame, extra_frame, settings, colors))
    navigation_planning_template_button.grid(row=3, column=0, padx=navigation_pad_x, pady=navigation_pad_small, sticky="e")
    navigation_planning_template_button.grid_remove()
    navigation_planning_button = ttk.Button(navigation_frame, style="ButtonNavigationLarge.TButton", text="1. Planning", command=lambda: settings.toggle_buttons([navigation_planning_automatic_button, navigation_planning_template_button]))
    navigation_planning_button.grid(row=1, column=0, padx=navigation_pad_x, pady=navigation_pad_large, sticky="ew")
    
    navigation_evaluation_Goals_button = ttk.Button(navigation_frame, style="ButtonNavigationSub.TButton", text="Clinical Goals*", command=lambda: print("Wooo"))
    navigation_evaluation_Goals_button.grid(row=5, column=0, padx=navigation_pad_x, pady=navigation_pad_small, sticky="e")
    navigation_evaluation_Goals_button.grid_remove()
    navigation_evaluation_NTCP_button = ttk.Button(navigation_frame, style="ButtonNavigationSub.TButton", text="NTCP*", command=lambda: print("Wooo"))
    navigation_evaluation_NTCP_button.grid(row=6, column=0, padx=navigation_pad_x, pady=navigation_pad_small, sticky="e")
    navigation_evaluation_NTCP_button.grid_remove()
    navigation_evaluation_button = ttk.Button(navigation_frame, style="ButtonNavigationLarge.TButton", text="2. Evaluation*", command=lambda: settings.toggle_buttons([navigation_evaluation_Goals_button, navigation_evaluation_NTCP_button]))
    navigation_evaluation_button.grid(row=4, column=0, padx=navigation_pad_x, pady=navigation_pad_large, sticky="ew")
    
    navigation_checks_collision_button = ttk.Button(navigation_frame, style="ButtonNavigationSub.TButton", text="Collision*", command=lambda: print("Wooo"))
    navigation_checks_collision_button.grid(row=8, column=0, padx=navigation_pad_x, pady=navigation_pad_small, sticky="e")
    navigation_checks_collision_button.grid_remove()
    navigation_checks_doseplan_button = ttk.Button(navigation_frame, style="ButtonNavigationSub.TButton", text="Doseplanning", command=lambda: check.doseplanning(main_frame, extra_frame, settings, colors))
    navigation_checks_doseplan_button.grid(row=9, column=0, padx=navigation_pad_x, pady=navigation_pad_small, sticky="e")
    navigation_checks_doseplan_button.grid_remove()
    navigation_checks_physics_button = ttk.Button(navigation_frame, style="ButtonNavigationSub.TButton", text="Physics*", command=lambda: print("Wooo"))
    navigation_checks_physics_button.grid(row=10, column=0, padx=navigation_pad_x, pady=navigation_pad_small, sticky="e")
    navigation_checks_physics_button.grid_remove()
    navigation_checks_button = ttk.Button(navigation_frame, style="ButtonNavigationLarge.TButton", text="3. Checks", command=lambda: settings.toggle_buttons([navigation_checks_collision_button, navigation_checks_doseplan_button, navigation_checks_physics_button]))
    navigation_checks_button.grid(row=7, column=0, padx=navigation_pad_x, pady=navigation_pad_large, sticky="ew")
    
    navigation_edit_image_button = ttk.Button(navigation_frame, style="ButtonNavigationSub.TButton", text="Quick image edit", command=lambda: quick_image_edit.build_ui(settings, colors, main_frame, extra_frame))
    navigation_edit_image_button.grid(row=12, column=0, padx=navigation_pad_x, pady=navigation_pad_small, sticky="e")
    navigation_edit_image_button.grid_remove()
    navigation_segmentation_button = ttk.Button(navigation_frame, style="ButtonNavigationLarge.TButton", text="4. Image/Contour", command=lambda: settings.toggle_buttons([navigation_edit_image_button]))
    navigation_segmentation_button.grid(row=11, column=0, padx=navigation_pad_x, pady=navigation_pad_large, sticky="ew")
    
    navigation_impexp_import_button = ttk.Button(navigation_frame, style="ButtonNavigationSub.TButton", text="Import", command=lambda: import_export.importer(main_frame, extra_frame, settings, colors))
    navigation_impexp_import_button.grid(row=14, column=0, padx=navigation_pad_x, pady=navigation_pad_small, sticky="e")
    navigation_impexp_import_button.grid_remove()
    navigation_impexp_export_button = ttk.Button(navigation_frame, style="ButtonNavigationSub.TButton", text="Export & Report*", command=lambda: print("Wooo"))
    navigation_impexp_export_button.grid(row=15, column=0, padx=navigation_pad_x, pady=navigation_pad_small, sticky="e")
    navigation_impexp_export_button.grid_remove()
    navigation_impexp_button = ttk.Button(navigation_frame, style="ButtonNavigationLarge.TButton", text="5. Import/Export", command=lambda: settings.toggle_buttons([navigation_impexp_import_button, navigation_impexp_export_button]))
    navigation_impexp_button.grid(row=13, column=0, padx=navigation_pad_x, pady=navigation_pad_large, sticky="ew")
    
    navigation_Quick4D_button = ttk.Button(navigation_frame, style="ButtonNavigationSub.TButton", text="Quick 4DCT preparation*", command=lambda: print("Wooo"))
    navigation_Quick4D_button.grid(row=17, column=0, padx=navigation_pad_x, pady=navigation_pad_small, sticky="e")
    navigation_Quick4D_button.grid_remove()
    navigation_other_button = ttk.Button(navigation_frame, style="ButtonNavigationLarge.TButton", text="6. Other tools*", command=lambda: settings.toggle_buttons([navigation_Quick4D_button]))
    navigation_other_button.grid(row=16, column=0, padx=navigation_pad_x, pady=navigation_pad_large, sticky="ew")
    
    separator4 = ttk.Separator(content_frame, orient="vertical", style="Border.TSeparator")
    separator4.grid(row=0, column=1, sticky="ns")
    
    main_frame = tk.Frame(content_frame, bg=colors.content_background, width=scale(1200))
    main_frame.grid(row=0, column=2, sticky="nsew", padx=scale(5), pady=scale(5))
    main_frame.grid_columnconfigure(0, weight=1)
    
    separator5 = ttk.Separator(content_frame, orient="vertical", style="Border.TSeparator")
    separator5.grid(row=0, column=3, sticky="ns")
    
    extra_frame = tk.Frame(content_frame, bg=colors.content_background, width=scale(500, True))
    extra_frame.grid(row=0, column=4, sticky="ns", padx=scale(5), pady=scale(5))
    extra_frame.grid_columnconfigure(0, weight=0) 
    extra_frame.grid_propagate(False)
    
    #Display welcome
    if True:
        ttk.Label(main_frame, text="Welcome!", style="Header1.TLabel").grid(row=0, column=0, padx=scale(5), pady=scale(5), sticky="nw")
        ttk.Label(main_frame, text="PLEASE SEND ERRORS to johsob!! THANKS :D", style="Content.TLabel").grid(row=1, column=0, padx=scale(5), pady=scale(5), sticky="nw")
    
    #Display news
    if news:
        startup_news = " - " + "\n - ".join(news)
        ttk.Label(main_frame, text=f"\n\nNew features in current version (v{version_number}):", style="Header1.TLabel").grid(row=2, column=0, padx=scale(5), pady=scale(5), sticky="nw")
        ttk.Label(main_frame, text=startup_news, style="Content.TLabel").grid(row=3, column=0, padx=scale(5), pady=scale(5), sticky="nw")
    
    root.mainloop()
    return app_mode

def restart_app(mode = None):
    mode = mode
    while True:
        match mode:
            case "normal":
                mode = app("normal")
            case "max":
                mode = app("max")
            case None:
                break

def main():
    restart_app("normal")
    
if __name__ == "__main__":
    main()
