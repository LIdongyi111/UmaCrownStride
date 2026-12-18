#include "WeightConfig.h"

#include <algorithm>
#include <fstream>
#include <iostream>
#include <sstream>
#include "../External/json.hpp"

using namespace std;
using json = nlohmann::json;

bool WeightConfig::loaded = false;
double WeightConfig::fiveStatusWeight[5] = { 1.0, 1.0, 1.0, 1.0, 1.0 };
int WeightConfig::fiveStatusTarget[5] = { 0, 0, 0, 0, 0 };
double WeightConfig::fiveStatusBelowTargetPenalty[5] = { 0.0, 0.0, 0.0, 0.0, 0.0 };
double WeightConfig::skillScoreScale = 1.0;
double WeightConfig::ptScoreRateOverride = -1.0;
double WeightConfig::uafAllWinBonus = 0.0;
double WeightConfig::uafWinPerColorBonus[3] = { 0.0, 0.0, 0.0 };

void WeightConfig::resetDefaults()
{
  loaded = false;
  for (int i = 0; i < 5; i++)
  {
    fiveStatusWeight[i] = 1.0;
    fiveStatusTarget[i] = 0;
    fiveStatusBelowTargetPenalty[i] = 0.0;
  }
  skillScoreScale = 1.0;
  ptScoreRateOverride = -1.0;
  uafAllWinBonus = 0.0;
  for (int c = 0; c < 3; c++)
    uafWinPerColorBonus[c] = 0.0;
}

bool WeightConfig::load(const std::string& path)
{
  resetDefaults();
  try
  {
    ifstream ifs(path);
    if (!ifs)
    {
      cout << "[WeightConfig] " << path << " not found, using default weights." << endl;
      return false;
    }

    stringstream ss;
    ss << ifs.rdbuf();
    ifs.close();
    string raw = ss.str();
    if (raw.size() >= 3 && (unsigned char)raw[0] == 0xEF && (unsigned char)raw[1] == 0xBB && (unsigned char)raw[2] == 0xBF)
      raw.erase(0, 3);

    json j = json::parse(raw, nullptr, true, true);
    if (j.contains("fiveStatusWeight") && j["fiveStatusWeight"].is_array() && j["fiveStatusWeight"].size() == 5)
    {
      for (int i = 0; i < 5; i++)
        fiveStatusWeight[i] = j["fiveStatusWeight"][i].get<double>();
    }
    if (j.contains("fiveStatusTarget") && j["fiveStatusTarget"].is_array() && j["fiveStatusTarget"].size() == 5)
    {
      for (int i = 0; i < 5; i++)
        fiveStatusTarget[i] = j["fiveStatusTarget"][i].get<int>();
    }
    if (j.contains("fiveStatusBelowTargetPenalty") && j["fiveStatusBelowTargetPenalty"].is_array() && j["fiveStatusBelowTargetPenalty"].size() == 5)
    {
      for (int i = 0; i < 5; i++)
        fiveStatusBelowTargetPenalty[i] = j["fiveStatusBelowTargetPenalty"][i].get<double>();
    }
    if (j.contains("skillScoreScale"))
      skillScoreScale = j["skillScoreScale"].get<double>();
    if (j.contains("ptScoreRateOverride"))
      ptScoreRateOverride = j["ptScoreRateOverride"].get<double>();
    if (j.contains("uafAllWinBonus"))
      uafAllWinBonus = j["uafAllWinBonus"].get<double>();
    if (j.contains("uafWinPerColorBonus") && j["uafWinPerColorBonus"].is_array() && j["uafWinPerColorBonus"].size() == 3)
    {
      for (int c = 0; c < 3; c++)
        uafWinPerColorBonus[c] = j["uafWinPerColorBonus"][c].get<double>();
    }

    loaded = true;
    cout << "[WeightConfig] loaded " << path
         << " | fiveW=[" << fiveStatusWeight[0] << "," << fiveStatusWeight[1] << ","
         << fiveStatusWeight[2] << "," << fiveStatusWeight[3] << "," << fiveStatusWeight[4] << "]"
         << " | target=[" << fiveStatusTarget[0] << "," << fiveStatusTarget[1] << ","
         << fiveStatusTarget[2] << "," << fiveStatusTarget[3] << "," << fiveStatusTarget[4] << "]"
         << " | skillScale=" << skillScoreScale
         << " | uafAllWinBonus=" << uafAllWinBonus << endl;
    return true;
  }
  catch (const std::exception& e)
  {
    cout << "[WeightConfig] failed to parse " << path << ": " << e.what() << " (using defaults)" << endl;
    resetDefaults();
    return false;
  }
}
