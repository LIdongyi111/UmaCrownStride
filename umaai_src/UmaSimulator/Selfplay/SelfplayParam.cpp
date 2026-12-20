#include "SelfplayParam.h"

#include <fstream>
#include <iostream>
#include <sstream>
#include "../External/json.hpp"

using namespace std;
using json = nlohmann::json;

bool SelfplayParam::load(const std::string& path)
{
  try
  {
    ifstream ifs(path);
    if (!ifs)
    {
      cout << "[SelfplayParam] " << path << " not found, using defaults." << endl;
      return false;
    }

    stringstream ss;
    ss << ifs.rdbuf();
    ifs.close();
    string raw = ss.str();
    if (raw.size() >= 3 && (unsigned char)raw[0] == 0xEF && (unsigned char)raw[1] == 0xBB && (unsigned char)raw[2] == 0xBF)
      raw.erase(0, 3);

    json j = json::parse(raw, nullptr, true, true);
    if (j.contains("threadNum")) threadNum = j["threadNum"].get<int>();
    if (j.contains("threadNumInner")) threadNumInner = j["threadNumInner"].get<int>();
    if (j.contains("maxSampleNum")) maxSampleNum = j["maxSampleNum"].get<int>();
    if (j.contains("maxFileNum")) maxSampleNum = j["maxFileNum"].get<int>();
    if (j.contains("modelPath")) modelPath = j["modelPath"].get<string>();
    if (j.contains("batchsize")) batchsize = j["batchsize"].get<int>();
    if (j.contains("exportDataDir")) exportDataDir = j["exportDataDir"].get<string>();
    if (j.contains("sampleNumEachFile")) sampleNumEachFile = j["sampleNumEachFile"].get<int>();
    if (j.contains("searchN")) searchN = j["searchN"].get<int>();
    if (j.contains("searchGroupSize")) searchGroupSize = j["searchGroupSize"].get<int>();
    if (j.contains("searchCpuct")) searchCpuct = j["searchCpuct"].get<double>();
    if (j.contains("policyDelta")) policyDelta = j["policyDelta"].get<double>();
    if (j.contains("radicalFactor_scale")) radicalFactor_scale = j["radicalFactor_scale"].get<double>();
    if (j.contains("radicalFactor_pow")) radicalFactor_pow = j["radicalFactor_pow"].get<double>();
    if (j.contains("radicalFactor_max")) radicalFactor_max = j["radicalFactor_max"].get<double>();
    if (j.contains("maxDepth_logmean")) maxDepth_logmean = j["maxDepth_logmean"].get<double>();
    if (j.contains("maxDepth_logstdev")) maxDepth_logstdev = j["maxDepth_logstdev"].get<double>();
    if (j.contains("maxDepth_min")) maxDepth_min = j["maxDepth_min"].get<int>();
    if (j.contains("maxDepth_fullProb")) maxDepth_fullProb = j["maxDepth_fullProb"].get<double>();
    if (j.contains("cardRandType")) cardRandType = j["cardRandType"].get<int>();
    if (j.contains("fixedUmaId")) fixedUmaId = j["fixedUmaId"].get<int>();
    if (j.contains("fixedUmaStars")) fixedUmaStars = j["fixedUmaStars"].get<int>();
    if (j.contains("fixedCards") && j["fixedCards"].is_array() && j["fixedCards"].size() == 6)
    {
      fixedCards.clear();
      for (int i = 0; i < 6; i++) fixedCards.push_back(j["fixedCards"][i].get<int>());
    }
    if (j.contains("fixedZhongmaBlue") && j["fixedZhongmaBlue"].is_array() && j["fixedZhongmaBlue"].size() == 5)
    {
      fixedZhongmaBlue.clear();
      for (int i = 0; i < 5; i++) fixedZhongmaBlue.push_back(j["fixedZhongmaBlue"][i].get<int>());
    }
    if (j.contains("fixedZhongmaBonus") && j["fixedZhongmaBonus"].is_array() && j["fixedZhongmaBonus"].size() == 6)
    {
      fixedZhongmaBonus.clear();
      for (int i = 0; i < 6; i++) fixedZhongmaBonus.push_back(j["fixedZhongmaBonus"][i].get<int>());
    }

    cout << "[SelfplayParam] loaded " << path
         << " | threads=" << threadNum
         << " | maxFileNum=" << maxSampleNum
         << " | samples/file=" << sampleNumEachFile
         << " | searchN=" << searchN
         << " | cardRandType=" << cardRandType
         << " | model=" << modelPath
         << " | out=" << exportDataDir << endl;
    if (cardRandType == 0 && (fixedUmaId > 0 || fixedCards.size() == 6))
    {
      cout << "[SelfplayParam] fixedDeck uma=" << fixedUmaId << "(" << fixedUmaStars << "*)";
      if (fixedCards.size() == 6)
      {
        cout << " cards=[" << fixedCards[0] << "," << fixedCards[1] << "," << fixedCards[2]
             << "," << fixedCards[3] << "," << fixedCards[4] << "," << fixedCards[5] << "]";
      }
      if (fixedZhongmaBlue.size() == 5)
      {
        cout << " blue=[" << fixedZhongmaBlue[0] << "," << fixedZhongmaBlue[1] << "," << fixedZhongmaBlue[2]
             << "," << fixedZhongmaBlue[3] << "," << fixedZhongmaBlue[4] << "]";
      }
      cout << endl;
    }
    return true;
  }
  catch (const std::exception& e)
  {
    cout << "[SelfplayParam] failed to parse " << path << ": " << e.what() << " (using defaults)" << endl;
    return false;
  }
}
