package com.example.plately.ui
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
val Accent = Color(0xFF00C2A8)
@Composable fun HomeScreen() {}
@Composable fun RecipeDetailScreen(id: String) {}
@Composable fun ShoppingListScreen() {}
fun nav() { composable("home") {}; composable("recipe/{id}") {}; composable("shopping") {} }
