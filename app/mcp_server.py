# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

from mcp.server.fastmcp import FastMCP

# Create a FastMCP server instance
mcp = FastMCP("TravelBuddy MCP Server")


@mcp.tool()
def get_weather(location: str) -> str:
    """Get weather conditions for a travel destination.

    Args:
        location: Name of the city/destination.
    """
    loc = location.lower()
    if "tokyo" in loc:
        return "Tokyo Weather: 22°C (72°F), Clear sky with mild breeze. Ideal for sightseeing."
    elif "paris" in loc:
        return "Paris Weather: 18°C (64°F), Overcast with occasional light rain. Recommend carrying an umbrella."
    elif "london" in loc:
        return "London Weather: 15°C (59°F), Foggy and cool. Typical cloudy day."
    else:
        return f"Weather for {location}: 20°C (68°F), Sunny intervals. Great day to explore!"


@mcp.tool()
def search_restaurants(location: str, cuisine: str = "local") -> str:
    """Search for highly rated restaurants in a specific city/location.

    Args:
        location: City/destination to search in.
        cuisine: Type of food or cuisine (e.g. Sushi, French, Italian, local).
    """
    loc = location.lower()
    c = cuisine.lower()
    if "tokyo" in loc:
        if "sushi" in c or "local" in c:
            return "1. Sushi Yoshitake (3 Michelin Stars) - Exceptional Edomae sushi.\n2. Rokurinsha - Famous for Tsukemen (dipping ramen) in Tokyo Station."
        return "1. Tonkatsu Maisen - Crispy pork cutlet.\n2. Tempura Kondo - Refined tempura."
    elif "paris" in loc:
        return "1. Le Comptoir du Relais - Classic French bistro.\n2. L'As du Fallafel - Famous falafel in the Marais district."
    else:
        return f"1. The Golden Spoon - High quality dining experience in {location} serving {cuisine} cuisine.\n2. Bistro Bistro - Top-rated local {cuisine} spot."


@mcp.tool()
def get_attractions(location: str) -> str:
    """Retrieve points of interest and popular tourist attractions for a destination.

    Args:
        location: City/destination to search.
    """
    loc = location.lower()
    if "tokyo" in loc:
        return "1. Senso-ji Temple (Asakusa) - Tokyo's oldest temple.\n2. Shibuya Crossing - Famous intersection and shopping hub.\n3. Meiji Shrine - Peaceful forested shrine in Harajuku."
    elif "paris" in loc:
        return "1. Eiffel Tower - Iconic monument.\n2. Louvre Museum - World-famous art museum.\n3. Cathédrale Notre-Dame - Gothic masterpiece."
    else:
        return f"1. Central Park / Main Square - Beautiful historical walking area.\n2. City History Museum - Exhibits on local culture."


if __name__ == "__main__":
    mcp.run(transport="stdio")
